"""`deskbuddy check`: every part, one line each, with what to do about the ones that don't work."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from .config import Config, Secrets, link_keys, models_dir
from .speech import models

GOOD, BAD, SKIP = "  ok  ", " FAIL ", "  --  "


class Report:
    def __init__(self, say: Callable[[str], None] = print) -> None:
        self._say, self.failed = say, 0

    def line(self, state: str, what: str, more: str = "") -> None:
        self.failed += state == BAD
        self._say(f"[{state}] {what}{': ' + more if more else ''}")

    def part(self, what: str, on: bool, test: Callable[[], str], hint: str) -> None:
        if not on:
            self.line(SKIP, what, "switched off in buddy.yaml")
            return
        try:
            self.line(GOOD, what, test())
        except Exception as exc:
            self.line(BAD, what, f"{exc}. {hint}")


def robot(cfg: Config, report: Report) -> None:
    parts = cfg.robot
    report.part("models", True, lambda: _models(models.ROBOT), "Run: deskbuddy fetch robot")
    report.part("neck", parts.neck.enabled, lambda: _neck(cfg), "See the guide, step 5")
    report.part("microphone board", parts.mic_board.enabled, _mics, "Is its USB cable in, and the privacy switch open?")
    report.part("sound", parts.audio.enabled, lambda: _sound(cfg),
                "Run: python -m sounddevice, and set the names in buddy.yaml")
    report.part("camera", parts.eyes.enabled, lambda: _camera(cfg), "Is the privacy switch open? See the guide, step 6")
    report.part("glow ring", parts.ring.enabled, lambda: _ring(cfg), "Turn SPI on in /boot/firmware/config.txt")
    report.part("privacy switch", parts.pins.enabled, lambda: _switch(cfg), "See the guide, step 4")
    report.part("hub", bool(cfg.hub.url), lambda: _hub(cfg), "The robot works alone until it answers")


def hub(cfg: Config, report: Report) -> None:
    from .pairing import robot_key

    def paired() -> str:
        try:
            return f"key {robot_key()[:8]}…"
        except SystemExit as exc:
            raise RuntimeError(str(exc)) from None

    report.part("robot paired", True, paired, "")
    report.part("models", True, lambda: _models(models.HUB), "Run: deskbuddy fetch hub")
    brain = Secrets("brain")
    report.part("Claude", cfg.brain.claude.enabled, lambda: "a key is set" if brain.get("ANTHROPIC_API_KEY") else _no(
        "no key"), "Put ANTHROPIC_API_KEY in secrets/brain.env")
    for name, other in cfg.brain.others.items():
        report.part(f"model {name}", True, lambda o=other: _model_server(o, brain), "Is that server on?")  # type: ignore[misc]
    servers = cfg.servers
    report.part("mail", servers.mail.enabled, lambda: "a password is set" if Secrets("mail").get("MAIL_PASSWORD") else _no(
        "no password"), "Put MAIL_PASSWORD in secrets/mail.env")
    report.part("phone", True, lambda: "a topic is set" if Secrets("phone").get("NTFY_TOPIC") else _no("no topic"),
                "Put NTFY_TOPIC in secrets/phone.env")


def _no(why: str) -> str:
    raise RuntimeError(why)


def _models(names: list[str]) -> str:
    missing = [n for n in names if not (models_dir() / n).exists()]
    return f"all {len(names)} are here" if not missing else _no(f"missing {', '.join(missing)}")


def _neck(cfg: Config) -> str:
    from .edge import dynamixel as d

    n = cfg.robot.neck
    bus = d.Bus.open(n.port, n.baud, n.echo)
    try:
        out = []
        for name, servo in (("pan", n.pan_id), ("tilt", n.tilt_id)):
            if bus.ping(servo) != d.MODEL:
                _no(f"the {name} servo (number {servo}) isn't answering")
            fault = bus.trouble(servo)
            if fault:
                _no(f"the {name} servo says {fault}")
            volts, warmth = bus.read(servo, d.PRESENT_VOLTAGE) / 10, bus.read(servo, d.PRESENT_TEMPERATURE)
            out.append(f"{name} {volts:.1f} V, {warmth} °C")
        return "; ".join(out)
    finally:
        bus.close()


def _mics() -> str:
    from .edge.micboard import MicBoard

    board = MicBoard.find()
    if board is None:
        return _no("not found")
    return f"firmware {board.version()}, last voice from {board.direction()[0]}°"


def _sound(cfg: Config) -> str:
    import sounddevice as sd

    names = [sd.query_devices(device or None, kind)["name"] for device, kind in (
        (cfg.robot.audio.input_device, "input"), (cfg.robot.audio.output_device, "output"))]
    return f"hears with {names[0]}, speaks with {names[1]}"


def _camera(cfg: Config) -> str:
    from .edge.vision import Webcam

    camera = Webcam(cfg.robot.eyes.camera)
    try:
        began, count = time.monotonic(), 0
        picture: Any = None
        while time.monotonic() - began < 2:
            picture = camera.frame()
            count += picture is not None
        if picture is None:
            return _no("no picture")
        return f"{picture.shape[1]} by {picture.shape[0]} at {count / 2:.0f} a second"
    finally:
        camera.close()


def _ring(cfg: Config) -> str:
    from .edge.lights import PEACH, GlowRing

    glow = GlowRing.open(cfg.robot.ring)
    glow.show([PEACH] * cfg.robot.ring.leds)
    time.sleep(1)
    glow.off()
    return f"{cfg.robot.ring.leds} lights were on for a second. Did you see all of them?"


def _switch(cfg: Config) -> str:
    from .edge.board import Board

    board = Board(cfg.robot.pins, lambda _: None)
    try:
        return "closed: microphones and camera have no power" if board.private else "open: microphones and camera are on"
    finally:
        board.close()


def _hub(cfg: Config) -> str:
    import httpx2 as httpx

    from .edge.link import trust

    began = time.monotonic()
    reply = httpx.get(cfg.hub.url.rstrip("/") + "/healthz", verify=trust(cfg.hub), timeout=5,
                      headers={"Authorization": f"Bearer {link_keys()['robot']}"})
    if reply.status_code != 200:
        return _no(f"it answered {reply.status_code}; pair again")
    servers = reply.json()["servers"]
    down = [n for n, state in servers.items() if state != "up"]
    return f"answers in {(time.monotonic() - began) * 1000:.0f} ms" + (f", but {', '.join(down)} is down" if down else "")


def _model_server(other: Any, secrets: Secrets) -> str:
    import httpx2 as httpx

    key = secrets.get(other.api_key)
    reply = httpx.get(other.base_url.rstrip("/") + "/models", timeout=5,
                      headers={"Authorization": f"Bearer {key}"} if key else {})
    reply.raise_for_status()
    names = [m["id"] for m in reply.json().get("data", [])]
    if other.model not in names:
        return _no(f"{other.model} isn't there; it has {', '.join(names[:5])}")
    return f"has {other.model}"


def bench(cfg: Config, say: Callable[[str], None] = print) -> None:
    """How fast this machine hears and speaks, with sentences it says to itself. No microphone needed."""
    import numpy as np

    from .speech.listen import Transcriber, at_16k
    from .speech.speak import Voices
    from .speech_text import Phrase

    logging.getLogger("deskbuddy").setLevel(logging.WARNING)
    folder = models_dir()
    began = time.monotonic()
    voices, hear = Voices(folder, cfg.speech), Transcriber(folder, cfg.speech)
    say(f"loading both models: {time.monotonic() - began:.1f} s")
    voices.make(Phrase("Warming up.", "en"))
    hear(np.zeros(16_000, np.float32))
    for lang, words in (("en", "The library closes at nine tonight."), ("fr", "Je voudrais un café, s'il vous plaît.")):
        spoke, heard = [], []
        text = ""
        for _ in range(3):
            began = time.monotonic()
            sound, rate = voices.make(Phrase(words, lang))
            spoke.append(time.monotonic() - began)
            began = time.monotonic()
            text = hear(at_16k(sound, rate))
            heard.append(time.monotonic() - began)
        length = len(sound) / rate
        say(f"{lang}: {length:.1f} s of speech. Made in {min(spoke):.2f} s ({length / min(spoke):.0f}x real time), "
            f"understood in {min(heard):.2f} s ({length / min(heard):.0f}x). It heard: {text}")


def timings(cfg: Config) -> None:
    """What the running robot has measured about itself."""
    import statistics

    import httpx2 as httpx

    try:
        got = httpx.get(f"http://127.0.0.1:{cfg.robot.port}/timings", timeout=5).json()
    except httpx.HTTPError:
        raise SystemExit("The robot isn't running here.") from None
    answers = [row["pause"] + row["sound"] for row in got["answers"]]
    if answers:
        ordered = sorted(answers)
        print(f"From your last word to its first sound: usually {statistics.median(ordered):.1f} s, "
              f"slowest {ordered[-1]:.1f} s, {len(ordered)} answers.")
    else:
        print("It hasn't answered anything aloud since it started.")
    rates = got["frames_per_second"]
    print(f"The screen draws {statistics.median(rates):.0f} frames a second, {min(rates)} at the slowest." if rates
          else "The screen hasn't counted its frames yet.")
