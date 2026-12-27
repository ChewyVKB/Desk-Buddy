"""Putting the robot together from whatever parts are really there.

A missing or broken part never stops the rest. The robot starts without it, and `deskbuddy check` names it.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

import httpx2 as httpx
import numpy as np

from ..approval import Signer
from ..config import Config, Secrets, data_dir, link_keys, models_dir
from ..hub.app import Hub
from ..speech.chain import Chain, SpeechServer
from ..speech.listen import after_wake
from ..speech_text import Phrase
from ..store import Store
from . import link as links
from .attention import Face
from .body import Body
from .motion import Neck
from .robot import Robot

log = logging.getLogger(__name__)


def build(cfg: Config, *, voice: bool = True, body: bool = True, pretend: bool = False) -> Robot:
    """`pretend` leaves out every part a desktop computer doesn't have."""
    folder = data_dir()
    signer = Signer.load(folder / "robot.key", cfg.robot.name)
    alone = not cfg.hub.url
    brain = Hub(cfg, Store(folder / "buddy.db"), signer.public, folder, standby=not alone)
    robot = Robot(cfg, signer, brain, alone=alone)
    if not alone:
        robot.link = links.Link(cfg.hub, link_keys()["robot"], hello=robot.hello, on_message=robot.receive,
                                on_up=robot.on_up, on_down=robot.on_down, on_trouble=robot.on_link_trouble,
                                free=robot.spare_is_free)
    if body:
        _body(robot, cfg, pretend)
    if cfg.robot.pins.enabled and not pretend:
        _try("the switch and buzzer", lambda: _board(robot, cfg))
    if not pretend:
        _try("the screen's lamp", lambda: _lamp(robot))
    if voice and cfg.robot.audio.enabled:
        _try("the voice", lambda: _voice(robot, cfg))
    return robot


def _try(what: str, work: Callable[[], None]) -> None:
    try:
        work()
    except Exception as exc:
        log.warning("%s: not available (%s)", what, exc)


def _body(robot: Robot, cfg: Config, pretend: bool) -> None:
    parts = cfg.robot
    bus = mics = ring = None
    if parts.neck.enabled and not pretend:
        from .dynamixel import Bus

        try:
            bus = Bus.open(parts.neck.port, parts.neck.baud, parts.neck.echo)
        except Exception as exc:
            log.warning("the neck: not available (%s)", exc)
    if parts.mic_board.enabled and not pretend:
        from .micboard import MicBoard

        mics = MicBoard.find()
    if parts.ring.enabled and not pretend:
        from .lights import GlowRing

        try:
            ring = GlowRing.open(parts.ring)
        except Exception as exc:
            log.warning("the glow ring: not available (%s)", exc)

    def trouble(text: str) -> None:
        robot.soon(lambda: robot.show({"t": "toast", "title": "Neck", "text": text}))

    robot.body = Body(parts, Neck(parts.neck, bus, trouble), mics=mics, ring=ring,
                      on_gaze=lambda x, y, seen: robot.soon(
                          lambda: robot.show({"t": "gaze", "x": round(x, 3), "y": round(y, 3), "seen": seen})))
    if parts.eyes.enabled and not pretend:
        _try("the camera", lambda: _eyes(robot, cfg))


def _eyes(robot: Robot, cfg: Config) -> None:
    from .vision import Eyesight, FaceFinder, Webcam

    finder = FaceFinder(models_dir(), cfg.robot.eyes.recognise_people)
    finder.known = [(row["name"], np.array(row["features"], np.float32))
                    for row in robot.brain.store.get("faces", [])]
    body = robot.body

    def faces(found: list[Face], taken: float) -> None:
        body.saw(found, taken)

    robot.eyes = Eyesight(cfg.robot.eyes, lambda: Webcam(cfg.robot.eyes.camera), finder, body.neck.where, faces)


def _board(robot: Robot, cfg: Config) -> None:
    from .board import Board

    robot.board = Board(cfg.robot.pins, lambda on: robot.soon(robot.set_private, on))


def _lamp(robot: Robot) -> None:
    from .board import Backlight, Shade

    robot.backlight = Backlight.find() or Shade(robot.cfg.robot.screen, robot.show)


class Later:
    """A model that loads in the background, so the robot is awake before its spare ears and voice are."""

    def __init__(self, what: str, make: Callable[[], Any]) -> None:
        self._what, self._make = what, make
        self._ready = threading.Event()
        self._it: Any = None
        self._problem = ""
        threading.Thread(target=self._load, daemon=True, name=f"load-{what}").start()

    def _load(self) -> None:
        try:
            self._it = self._make()
        except Exception as exc:
            self._problem = str(exc)
            log.warning("%s on the robot: not available (%s)", self._what, exc)
        self._ready.set()

    def get(self) -> Any:
        self._ready.wait(60)
        if self._it is None:
            raise RuntimeError(self._problem or f"{self._what} took too long to load")
        return self._it


def speech(cfg: Config) -> tuple[Chain, Chain, Later]:
    """How it hears and how it speaks: the fast server first, the robot's own models when that is away."""
    from ..speech.listen import Transcriber, WithFrench
    from ..speech.speak import Voices

    folder = models_dir()
    hears = Later("listening", lambda: Transcriber(folder, cfg.speech))
    speaks = Later("speaking", lambda: Voices(folder, cfg.speech))

    def make(phrase: Phrase) -> tuple[np.ndarray, int]:
        sound, rate = speaks.get().make(phrase)
        return sound, rate

    hear = WithFrench(lambda sound: str(hears.get()(sound)), make)

    listening: list[tuple[str, Callable[..., Any]]] = [("robot", hear)]
    speaking: list[tuple[str, Callable[..., Any]]] = [("robot", make)]
    if cfg.speech.server or cfg.hub.url:
        far = (SpeechServer(cfg.speech.server, Secrets("speech").get("SPEECH_KEY"), cfg.speech) if cfg.speech.server
               else SpeechServer(cfg.hub.url.rstrip("/") + "/v1", link_keys()["robot"], cfg.speech, links.trust(cfg.hub)))
        listening.insert(0, ("hub", far.hear))
        speaking.insert(0, ("hub", far.make))
    return Chain(listening), Chain(speaking), hears


class _Synth:
    def __init__(self, chain: Chain) -> None:
        self._chain = chain

    def make(self, phrase: Phrase) -> tuple[np.ndarray, int]:
        sound, rate = self._chain(phrase)
        return sound, rate


def _voice(robot: Robot, cfg: Config) -> None:
    from ..speech.listen import SpeechGate, WakeWord
    from ..speech.speak import Mouth, SoundCard
    from .ears import Callbacks, Ears

    folder = models_dir()
    hearing, speaking, own_ears = speech(cfg)

    def level(value: float) -> None:
        if robot.body:
            robot.body.level = value
        if value > 0.02:
            robot.soon(robot.sounding)
        robot.soon(lambda: robot.show({"t": "mouth", "level": round(value, 2)}))

    def hearing_level(value: float) -> None:
        if robot.body:
            robot.body.level = value
        robot.soon(lambda: robot.show({"t": "hearing", "level": round(value, 2)}))

    robot.voice = Mouth(_Synth(speaking), SoundCard(cfg.robot.audio), robot.volume, robot.talking, level)
    robot.transcribe = lambda sound, lang="": str(hearing(sound, lang))

    def second_look(sound: np.ndarray) -> bool:
        # Always the robot's own model: sound from before the wake phrase never leaves the robot, not even to the hub.
        return after_wake(own_ears.get()(sound), cfg.speech.wake_phrases) is not None

    voice = robot.voice
    robot.ears = Ears(
        WakeWord(folder, cfg.speech.wake_phrases, cfg.speech.wake_sensitivity),
        SpeechGate(folder, cfg.speech.pause_ends_turn_seconds),
        Callbacks(lambda: robot.soon(robot.on_wake), lambda sound: robot.soon(robot.on_sound, sound),
                  lambda: robot.soon(robot.on_silence), hearing_level),
        echo_cancelled=cfg.robot.audio.echo_cancelled, talking=lambda: not voice.quiet.is_set(),
        pause=cfg.speech.pause_ends_turn_seconds, patience=cfg.speech.follow_up_seconds,
        second_look=second_look if cfg.speech.wake_second_look else None)


def hub_client(cfg: Config) -> httpx.AsyncClient | None:
    if not cfg.hub.url:
        return None
    return httpx.AsyncClient(base_url=cfg.hub.url, verify=links.trust(cfg.hub),
                             headers={"Authorization": f"Bearer {link_keys()['robot']}"},
                             timeout=httpx.Timeout(10, read=None))
