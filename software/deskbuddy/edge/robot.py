"""The robot: ears, voice, face, neck and lights around one conversation.

It keeps two things for itself that the hub can never do: signing a permission slip, and noticing that the hub has
gone. When it has, a small copy of the hub that lives here takes over until it is back.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any, Protocol

import numpy as np

from ..approval import SCOPES, NotApproved, Signer, describe
from ..config import Config
from ..hub.app import Hub
from ..protocol import (
    Caption,
    Chime,
    Confirm,
    ConfirmGone,
    Done,
    Feel,
    FromHub,
    FromRobot,
    Heard,
    Hello,
    Hush,
    Look,
    Music,
    Photo,
    Say,
    Snapshot,
    State,
    Status,
    Sync,
    Tap,
    Thinking,
    Toast,
    Verdict,
    View,
)
from ..speech.listen import after_wake
from ..speech_text import Phrase, yes_or_no
from ..store import iso, now_utc
from ..tutor import compare
from .reflexes import Reflex, mood, reflex

log = logging.getLogger(__name__)
TOO_SOON = 0.6  # a finger that was already on its way can't approve something that just appeared


class Speaks(Protocol):
    quiet: threading.Event
    volume: float

    def say(self, phrase: Phrase) -> None: ...
    def play(self, samples: np.ndarray, rate: int) -> None: ...
    def hush(self) -> None: ...


class Silence:
    """Stands in for the voice when there is none, or its power is cut: it waits as long as the reading takes."""

    def __init__(self, on_talking: Callable[[bool], None], words_per_second: float = 4.0) -> None:
        self._on_talking, self._rate = on_talking, words_per_second
        self.quiet = threading.Event()
        self.quiet.set()
        self.volume = 0.0
        self._ends = 0.0
        self._timer: asyncio.TimerHandle | None = None

    def say(self, phrase: Phrase) -> None:
        loop = asyncio.get_running_loop()
        self._ends = max(self._ends, loop.time()) + 0.4 + len(phrase.text.split()) / self._rate
        if self._timer:
            self._timer.cancel()
        self._timer = loop.call_at(self._ends, self._over)
        if self.quiet.is_set():
            self.quiet.clear()
            self._on_talking(True)

    def play(self, samples: np.ndarray, rate: int) -> None: ...

    def hush(self) -> None:
        if self._timer:
            self._timer.cancel()
        if not self.quiet.is_set():
            self._over()

    def _over(self) -> None:
        self._timer, self._ends = None, 0.0
        self.quiet.set()
        self._on_talking(False)


def chime_sound(rate: int = 24_000) -> tuple[np.ndarray, int]:
    """Three soft notes, made here so no sound file is needed."""
    out = np.zeros(int(rate * 1.1), np.float32)
    for i, note in enumerate((659.3, 830.6, 987.8)):
        t = np.arange(int(rate * 0.75)) / rate
        tone = (np.sin(2 * np.pi * note * t) + 0.25 * np.sin(4 * np.pi * note * t)) * np.exp(-t * 6)
        tone *= np.minimum(1, t / 0.008)
        at = int(rate * 0.14 * i)
        out[at:at + len(tone)] += tone.astype(np.float32) * 0.22
    return out, rate


class Robot:
    def __init__(self, cfg: Config, signer: Signer, brain: Hub, *, alone: bool) -> None:
        """`brain` is the hub that lives here. `alone` is True when it is the only one."""
        self.cfg, self.signer, self.brain, self.alone = cfg, signer, brain, alone
        self.link: Any = None
        self.show: Callable[[dict[str, Any]], None] = lambda _: None  # to the screen
        self.voice: Speaks | None = None
        self.ears: Any = None
        self.body: Any = None
        self.eyes: Any = None
        self.board: Any = None
        self.backlight: Any = None
        self.transcribe: Callable[..., str] | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.silent = Silence(self._on_talking)
        store = brain.store
        self.volume = float(store.get("volume", cfg.robot.audio.volume))
        self.muted = bool(store.get("muted", False))

        self.private = False
        self.asleep = False
        self.night = False
        self.view: dict[str, Any] = {"kind": "face", "data": {}}
        self.status = Status()
        self.pending: Confirm | None = None
        self._finger = False
        self._shown = 0.0
        self._then: Done | None = None
        self._thinking = False
        self._unanswered: Heard | None = None
        self._down_since = ""
        self._link_trouble = ""
        self._state = State()
        self._tasks: set[asyncio.Task[Any]] = set()
        self._mode = ""
        self._first_words = False
        self.timings: deque[dict[str, float]] = deque(maxlen=50)
        self._watch: dict[str, float] = {}
        self.frame_rates: deque[int] = deque(maxlen=60)  # five minutes of the screen counting its own frames

    # -- starting and stopping --------------------------------------------------------------------

    async def start(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.brain.awake = self.alone or not self.connected
        await self.brain.start()
        self.brain.attach(self._from_here)
        self.brain.greet()
        self._down_since = str(self.brain.store.get("down_since", "") or iso(now_utc()))
        if self.link is not None:
            self._spawn(self.link.run())
        self._spawn(self._tell_state())
        if self.body:
            self.body.start()
        if self.ears:
            self.ears.start(self.cfg.robot.audio.input_device)
        if self.eyes:
            self.eyes.start()
        if self.board:
            self.set_private(self.board.private)
        self._show_mode()

    async def stop(self) -> None:
        for task in [*self._tasks]:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        for part in (self.ears, self.eyes, self.body):
            if part:
                await asyncio.to_thread(part.stop)
        if self.board:
            self.board.close()
        await self.brain.stop()

    def _spawn(self, work: Any) -> None:
        task = asyncio.get_running_loop().create_task(work)
        self._tasks.add(task)

        def done(t: asyncio.Task[Any]) -> None:
            self._tasks.discard(t)
            if not t.cancelled() and t.exception():
                log.error("something went wrong", exc_info=t.exception())

        task.add_done_callback(done)

    def soon(self, call: Callable[..., Any], *args: Any) -> None:
        """From any thread, into the one that everything here runs in."""
        if self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(call, *args)

    # -- the two hubs -----------------------------------------------------------------------------

    @property
    def connected(self) -> bool:
        return bool(self.link and self.link.up)

    def tell(self, message: FromRobot) -> None:
        """To whichever hub is in charge now."""
        if self.connected:
            self.link.send(message)
        elif self.brain.awake:
            self._spawn(self.brain.handle(message))

    def _from_here(self, message: Any) -> None:
        if self.brain.awake:
            self.receive(message)

    async def spare_is_free(self) -> None:
        """The hub is back, but a sentence, a question or a card session with the spare is finished first."""
        for _ in range(240):
            if self.alone or not (self.brain.turn_running() or self.brain.approvals.pending or self.brain.drill.now
                                  or not self.mouth.quiet.is_set()):
                return
            await asyncio.sleep(0.5)

    def hello(self) -> list[FromRobot]:
        """The first words on a new line: who this is, and what was done meanwhile."""
        return [Hello(device=self.cfg.robot.name, public_key=self.signer.public),
                Sync(**self.brain.changes(self._down_since))]

    def on_up(self) -> None:
        log.info("the hub is in charge")
        self.brain.awake = False
        self.brain.interrupt()
        self.tell(self._state)
        self.brain.store.put("down_since", "")
        self._down_since = ""
        self.show({"t": "link", "up": True})

    def on_down(self) -> None:
        log.warning("the hub is gone: carrying on alone")
        self._down_since = iso(now_utc())
        self.brain.store.put("down_since", self._down_since)
        self._drop_question()
        self.brain.awake = True
        self.brain.state = self._state
        self.brain.french, self.brain.guest = self.status.french, self.status.guest
        self.brain.brain.guest = self.status.guest
        self.brain.greet()
        self.show({"t": "link", "up": False})
        # A question that got no answer yet isn't lost. The spare can only do things inside this robot, so asking it
        # again can't send or order anything twice.
        if self._unanswered:
            waiting, self._unanswered = self._unanswered, None
            self.tell(waiting)
        else:
            self._thinking = False
            self._show_mode()

    def on_link_trouble(self, problem: str) -> None:
        if problem and problem != self._link_trouble:
            log.warning(problem)
            self.show({"t": "toast", "title": "Hub", "text": problem})
        self._link_trouble = problem

    # -- what a hub says --------------------------------------------------------------------------

    def receive(self, m: FromHub) -> None:
        match m:
            case Say():
                self._say(m)
            case Done():
                self._unanswered = None
                self._thinking = False
                self._then = m
                self._carry_on()
            case Hush():
                self.mouth.hush()
            case Thinking():
                self._thinking = True
                self._first_words = True
                self._show_mode()
            case Caption():
                self.show(m.model_dump())
            case View():
                self.view = {"kind": m.kind, "data": m.data}
                self.show(m.model_dump())
            case Feel():
                self.feel(m.name)
            case Chime():
                self._chime()
            case Confirm():
                self._confirm(m)
            case ConfirmGone():
                if self.pending and self.pending.id == m.id:
                    self._drop_question()
            case Look():
                self._spawn(self._photo(m))
            case Snapshot():
                if not self.brain.awake:
                    self.brain.merge(m)
            case Status():
                self.status = m
                if self.body:
                    self.body.french = m.french
                self._sleep(m.asleep)
                self.show(m.model_dump())
            case Music() | Toast():
                self.show(m.model_dump())
            case _:
                pass

    # -- speaking ---------------------------------------------------------------------------------

    @property
    def mouth(self) -> Speaks:
        # The privacy switch also cuts the power of the board that drives the speaker.
        return self.silent if self.private or self.muted or self.voice is None else self.voice

    def _say(self, m: Say) -> None:
        self._unanswered = None
        self._mark("answer")
        if self._first_words:
            self._first_words = False
            self.feel(mood(m.text))
        self.mouth.say(Phrase(m.text, m.lang))

    def _own_words(self, text: str) -> None:
        """Something the robot says by itself."""
        self.show({"t": "caption", "role": "buddy", "text": text, "final": True})
        self.mouth.say(Phrase(text, "en"))

    def talking(self, on: bool) -> None:
        """From the voice's own thread."""
        self.soon(self._on_talking, on)

    def _on_talking(self, on: bool) -> None:
        if on:
            if self.mouth is self.silent:
                self.sounding()
            self._show_mode()
        else:
            self._carry_on()

    def sounding(self) -> None:
        """The first sound of an answer has really left the speaker, or its first words are on the screen."""
        if "end" in self._watch:
            self._mark("sound")
            self._finish_watch()

    def _carry_on(self) -> None:
        """After the last word: listen for an answer, or rest."""
        if not self.mouth.quiet.is_set():
            return
        if self._then is None:
            self._show_mode()
            return
        then, self._then = self._then, None
        if then.listen and self.ears and not self.private:
            self.ears.open(then.patience, then.pause)
        self._show_mode()

    def _chime(self) -> None:
        if self.private or self.muted or self.voice is None:
            if self.board:
                self._spawn(asyncio.to_thread(self.board.chime))
            self.show({"t": "chime"})
        else:
            self.voice.play(*chime_sound())

    def set_volume(self, level: float, muted: bool = False) -> None:
        self.volume, self.muted = min(1.0, max(0.05, level)), muted
        if self.voice:
            self.voice.volume = self.volume
        if muted:
            self.mouth.hush()
        self.brain.store.put("volume", self.volume)
        self.brain.store.put("muted", muted)
        self.show({"t": "volume", "level": 0 if muted else round(self.volume, 2)})

    # -- hearing ----------------------------------------------------------------------------------

    def on_wake(self) -> None:
        self.mouth.hush()
        if self.pending is None:  # "hey buddy, yes" answers the question that is open
            self._then = None
            self.tell(Tap(do="wake"))
        self.feel("perk")
        if self.body and self.body.attention.follow == "speaker":
            self.body.attention.target = None
        self._show_mode()

    def on_sound(self, sound: np.ndarray) -> None:
        self._watch = {"end": time.monotonic()}
        self._thinking = True
        self._show_mode()
        self._spawn(self._understand(sound))

    def on_silence(self) -> None:
        if self.pending is None:
            self.show({"t": "caption", "role": "you", "text": "", "final": True})
        self._show_mode()

    async def _understand(self, sound: np.ndarray) -> None:
        text = ""
        if self.transcribe:
            try:
                text = await self._second_opinion(sound, await asyncio.to_thread(self.transcribe, sound))
            except Exception:
                log.exception("could not understand that")
                self._thinking = False
                self._own_words("My ears aren't working right now.")
                return
        rest = after_wake(text, self.cfg.speech.wake_phrases)
        text = text if rest is None else rest
        self._mark("text")
        if not text.strip():
            self._thinking = False
            if rest is not None and self.ears:  # only "hey buddy": now the question comes
                self.ears.open(self.cfg.speech.follow_up_seconds, self.cfg.speech.pause_ends_turn_seconds)
            self._show_mode()
            return
        self.heard(text)

    async def _second_opinion(self, sound: np.ndarray, text: str) -> str:
        """In a speaking exercise the wanted line is known. Before it calls an answer wrong, it listens to the same
        recording again with French ears, and believes the better of the two."""
        exercise = self.view["data"] if self.view["kind"] == "say" else {}
        wanted = str(exercise.get("french") or "")
        if not wanted or exercise.get("score") is not None or after_wake(text, self.cfg.speech.wake_phrases) is not None:
            return text
        first = compare(wanted, text).score
        if first == 100 or (first == 0 and reflex(text)) or not self.transcribe:
            return text
        again = await asyncio.to_thread(self.transcribe, sound, "fr")
        return again if compare(wanted, again).score > first else text

    def heard(self, text: str, via: str = "voice") -> None:
        if self.pending is not None:
            self._thinking = False
            self._answer_aloud(text)
            return
        what = reflex(text)
        if what is not None:
            self._thinking = False
            self.show({"t": "caption", "role": "you", "text": text, "final": True})
            self._act(what)
            return
        names = self.body.names() if self.body else []
        message = Heard(text=text[:20_000], via="typed" if via == "typed" else "voice",
                        who=names[0] if len(names) == 1 and via == "voice" else "")
        self._unanswered = message
        self._thinking = True
        self._show_mode()
        self.tell(message)

    def _act(self, what: Reflex) -> None:
        step = 0.15
        if what.do in ("volume", "louder", "quieter", "unmute"):
            level = {"volume": what.value, "louder": self.volume + step, "quieter": self.volume - step}.get(
                what.do, self.volume)
            self.set_volume(level)
        elif what.do == "mute":
            self.set_volume(self.volume, muted=True)
        elif what.do == "sleep":
            self.tell(Tap(do="sleep", value=True))
        elif self.body:
            self.body.attention.follow = "off" if what.do == "away" else self.cfg.robot.eyes.follow
            if what.do == "away":
                self.body.neck.look(35 if self.body.neck.where()[0] <= 0 else -35, 6)
        if what.do in ("look", "louder", "quieter", "volume"):
            self.feel("nod")
        if what.say:
            self._own_words(what.say)
        self._show_mode()

    # -- permission -------------------------------------------------------------------------------

    def _confirm(self, m: Confirm) -> None:
        """Ask the person. The words come from this robot's own `describe`, never from the hub."""
        scope = SCOPES.get(m.scope)
        try:
            lines, body = describe(m.audience, m.scope, m.payload)
        except (KeyError, TypeError, ValueError):
            scope, lines, body = None, [], ""
        if scope is None:
            self.tell(Verdict(id=m.id, answer="no"))
            return
        self.pending, self._shown = m, time.monotonic()
        # Money and machines always need a finger. So does anything decided while a stranger's words were being read.
        self._finger = not scope.voice or bool(m.careful) or not self.cfg.robot.voice_may_approve
        self._dim()  # wakes a dark screen first
        self.show({"t": "confirm", "id": m.id, "title": scope.title, "yes": scope.yes, "lines": lines, "body": body,
                   "careful": m.careful, "hold": self._finger, "seconds": m.seconds})
        if self.body:
            self.body.alert = True
        self._own_words(f"{scope.title} Hold {scope.yes} on my screen." if self._finger else scope.title)
        self._then = Done(listen=True, patience=20, pause=0.7)

    def _drop_question(self) -> None:
        if self.pending is None:
            return
        self.show({"t": "confirm_gone", "id": self.pending.id})
        self.pending = None
        if self.body:
            self.body.alert = False
        if self.ears:
            self.ears.close()

    def verdict(self, id_: str, answer: str, via: str, words: str = "", held: bool = False) -> str:
        """Returns why it was refused, or nothing."""
        m = self.pending
        if m is None or m.id != id_:
            return "That question is gone."
        token = ""
        if answer == "yes":
            if via == "touch" and time.monotonic() - self._shown < TOO_SOON:
                return "Too quick."
            if self._finger and not (via == "touch" and held):
                return "That one needs a finger."
            try:
                token = self.signer.sign(m.audience, m.scope, m.payload, via)
            except NotApproved as exc:
                return str(exc)
        self.brain.store.note(f"asked: {m.scope}", answer, via)
        self._drop_question()
        self.feel({"yes": "nod", "no": "shake"}.get(answer, ""))
        self._thinking = True
        self.tell(Verdict(id=id_, answer="yes" if token else "change" if answer == "change" else "no", words=words[:2000],
                          token=token))
        self._show_mode()
        return ""

    def _answer_aloud(self, text: str) -> None:
        assert self.pending is not None
        said = yes_or_no(text)
        if said is True and self._finger:
            self._own_words("That one needs your finger. Hold the button on my screen.")
            self._then = Done(listen=True, patience=20, pause=0.7)
            return
        self.verdict(self.pending.id, {True: "yes", False: "no", None: "change"}[said], "voice",
                     "" if said is not None else text)

    # -- the screen's fingers ---------------------------------------------------------------------

    def touched(self, m: dict[str, Any]) -> None:
        """A message from the screen. It is checked like anything else that comes from outside this file."""
        kind = m.get("t")
        if kind == "tap":
            tap = Tap.model_validate(m)
            if tap.do in ("stop", "close", "wake", "next", "rate", "answer"):
                self.mouth.hush()
            self.tell(tap)
        elif kind == "poke":
            self.poke()
        elif kind == "verdict":
            problem = self.verdict(str(m.get("id")), str(m.get("answer")), "touch", held=m.get("held") is True)
            if problem and self.pending:
                self.show({"t": "confirm_nudge", "text": problem})
        elif kind == "typed" and str(m.get("text", "")).strip():
            self.heard(str(m["text"]).strip()[:20_000], via="typed")
        elif kind == "frames":
            self.frame_rates.append(int(m["rate"]))
        elif kind == "volume":
            self.set_volume(float(m.get("level", 0.5)))

    def poke(self) -> None:
        """A finger on the face: wake up and listen, or be quiet."""
        if self.asleep:
            self.tell(Tap(do="sleep", value=False))
        if not self.mouth.quiet.is_set() or self._thinking:
            self.mouth.hush()
            self._thinking = False
            self.tell(Tap(do="stop"))
        elif self.ears and self.ears.listening:
            self.ears.close()
        else:
            self.on_wake()
            if self.ears and not self.private:
                self.ears.open(self.cfg.speech.follow_up_seconds, self.cfg.speech.pause_ends_turn_seconds)
        self._show_mode()

    # -- the camera -------------------------------------------------------------------------------

    async def _photo(self, m: Look) -> None:
        if self.private or self.eyes is None or not self.eyes.working:
            why = "Privacy is on, so the camera has no power." if self.private else "The camera isn't working."
            self.tell(Photo(req=m.req, problem=why))
            return
        for left in (3, 2, 1):
            self.show({"t": "look", "count": left, "why": m.why})
            await asyncio.sleep(0.8)
        self.show({"t": "look", "count": 0, "why": m.why})
        try:
            jpeg = await asyncio.to_thread(self.eyes.photo)
            self.tell(Photo(req=m.req, jpeg=base64.b64encode(jpeg).decode()))
        except Exception as exc:
            self.tell(Photo(req=m.req, problem=str(exc)[:200]))
        finally:
            await asyncio.sleep(0.5)
            self.show({"t": "look", "count": -1, "why": ""})

    # -- privacy, sleep and body ------------------------------------------------------------------

    def set_private(self, on: bool) -> None:
        """The switch has been moved. It already cut the power; this only makes the rest of the robot act like it."""
        if on == self.private:
            return
        if on:
            self.mouth.hush()
        self.private = on
        if self.ears:
            self.ears.muted = on
            self.ears.close()
        if self.eyes:
            self.eyes.private = on
        self.show({"t": "private", "on": on})
        self._show_mode()
        self._send_state()

    def _sleep(self, asleep: bool) -> None:
        if asleep == self.asleep:
            return
        self.asleep = asleep
        if self.body:
            self.body.neck.sleep(asleep)
        if not asleep:
            self.feel("perk")
        self._show_mode()

    def feel(self, name: str) -> None:
        if not name:
            return
        self.show({"t": "feel", "name": name})
        if self.body:
            self.body.gesture(name)

    def mode(self) -> str:
        if not self.mouth.quiet.is_set():
            return "speaking"
        if self.ears and self.ears.listening:
            return "listening"
        if self._thinking:
            return "thinking"
        return "sleeping" if self.asleep else "idle"

    def _show_mode(self) -> None:
        mode = self.mode()
        if self.body:
            self.body.mode = "private" if self.private and mode in ("idle", "sleeping") else mode
        if mode != self._mode:
            self._mode = mode
            self.show({"t": "mode", "mode": mode})

    def screen_state(self) -> list[dict[str, Any]]:
        """Everything a screen needs to draw itself from nothing."""
        out: list[dict[str, Any]] = [
            {"t": "mode", "mode": self.mode()}, {"t": "private", "on": self.private},
            {"t": "link", "up": self.alone or self.connected}, {"t": "night", "on": self.night},
            {"t": "volume", "level": 0 if self.muted else round(self.volume, 2)}, self.status.model_dump(),
            {"t": "view", **self.view}]
        if hasattr(self.backlight, "level"):
            out.append({"t": "light", "level": round(self.backlight.level, 3)})
        if self.pending:
            m, scope = self.pending, SCOPES[self.pending.scope]
            lines, body = describe(m.audience, m.scope, m.payload)
            out.append({"t": "confirm", "id": m.id, "title": scope.title, "yes": scope.yes, "lines": lines, "body": body,
                        "careful": m.careful, "hold": self._finger,
                        "seconds": max(1, m.seconds - (time.monotonic() - self._shown))})
        return out

    async def _tell_state(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            self._send_state()
            self._dim()
            night = self.brain.quiet_now()
            if night != self.night:
                self.night = night
                self.show({"t": "night", "on": night})

    def _dim(self) -> None:
        if self.backlight:
            self.backlight.towards(self._brightness())

    def _brightness(self) -> float:
        light = self.cfg.robot.screen
        if self.asleep and self.pending is None and self.mode() == "sleeping":
            return light.asleep
        return light.night if self.night else light.brightness

    def _send_state(self) -> None:
        trouble = [t for t in (self.body.neck.trouble if self.body else "", self._link_trouble) if t]
        if self.eyes and not self.eyes.working and not self.private:
            trouble.append("The camera isn't answering.")
        state = State(private=self.private, someone=bool(self.body and self.body.someone()),
                      people=self.body.names() if self.body else [], speaking=not self.mouth.quiet.is_set(),
                      trouble=trouble)
        if state != self._state:
            self._state = state
            self.tell(state)

    # -- how fast it was --------------------------------------------------------------------------

    def _mark(self, what: str) -> None:
        if "end" in self._watch and what not in self._watch:
            self._watch[what] = time.monotonic()

    def _finish_watch(self) -> None:
        w = self._watch
        if "sound" in w and "answer" in w:
            begun = w["end"]
            row: dict[str, float] = {k: round(w[k] - begun, 3) for k in ("text", "answer", "sound") if k in w}
            row["pause"] = self.cfg.speech.pause_ends_turn_seconds
            self.timings.append(row)
            log.info("understood after %(text).2f s, first words %(answer).2f s, first sound %(sound).2f s", row)
        self._watch = {}

