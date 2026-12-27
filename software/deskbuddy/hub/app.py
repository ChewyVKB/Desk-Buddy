"""The hub itself: takes what the robot heard, decides who answers, and sends back words, cards and moods.

It never touches a microphone, a motor or a file outside its own folder. Everything it wants done in the room, it asks
the robot for; everything it wants done elsewhere goes through a tool server that checks for the robot's signature.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
import random
import re
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx2 as httpx

from ..approval import Checker, NotApproved, Used
from ..config import Config, Secrets
from ..problem import ToolProblem
from ..protocol import (
    Caption,
    Chime,
    Done,
    Feel,
    FromRobot,
    Heard,
    Hello,
    Hush,
    Look,
    Message,
    Music,
    Photo,
    Ping,
    Pong,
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
    Welcome,
)
from ..servers.base import kit
from ..servers.phone import push
from ..speech_text import Phrase, Speaker, for_screen, yes_or_no
from ..store import Store, iso, new_id, now_utc
from ..times import say_when
from ..tutor import Tutor
from . import agents, drill, memory, planner, quick, self_control, watch
from .approvals import Approvals, declined
from .brain.base import BrainError, Turn
from .brain.persona import situation
from .brain.router import Brain
from .gateway import Gateway
from .toolbox import Picture, Tool, Toolbox

log = logging.getLogger(__name__)
STOP = re.compile(r"^\W*(stop|never ?mind|cancel( that)?|be quiet|shut up|shush|enough|quiet|arrête|ça suffit)\W*$", re.I)
THINK_HARD = re.compile(r"\b(think (hard|carefully|it through)|take your time|réfléchis bien)\b", re.I)
SCHOOL = re.compile(r"\b(homework|solve|equation|integral|derivative|proof|prove|essay|explain|quiz me|study guide|"
                    r"flash ?cards?)\b", re.I)


def _nobody(_: Message) -> None:
    """Where messages go while no robot is connected."""


class Hub:
    def __init__(self, cfg: Config, store: Store, robot_key: str, folder: Path, *, standby: bool = False,
                 http: httpx.AsyncClient | None = None, secrets: dict[str, Secrets] | None = None) -> None:
        self.cfg, self.store, self.robot_key, self.folder, self.standby = cfg, store, robot_key, folder, standby
        self.http = http or httpx.AsyncClient(timeout=20, headers={"User-Agent": "DeskBuddy/1.0"})
        self.secrets = secrets or {}
        self.out: Callable[[Message], None] = _nobody
        self.toolbox = Toolbox()
        self.tutor = Tutor(store, self.now, cfg.study.new_cards_per_day)
        self.memory = memory.register(self)
        self.brain = Brain(cfg, store, self.toolbox, self.memory.facts, only_local=standby)
        self.approvals = Approvals(self.send)
        folder.mkdir(parents=True, exist_ok=True)
        self.checker = Checker("hub", robot_key, Used(folder / ("standby-slips.db" if standby else "hub-slips.db")))
        self.planner = planner.register(self)
        self.drill = drill.register(self)
        self.agents = None if standby else agents.register(self)
        self.watch = watch.Watch(self)
        self_control.register(self)
        self.gateway = Gateway(self)
        self._phone = kit(cfg, "phone", robot_key, self.http, folder / "servers", self.secrets.get("phone"))
        self.toolbox.permit = self._permit
        self.toolbox.on_run = lambda name, r: store.note(name, "error" if r.error else "ok", r.outside)

        self.state = State()
        self.view: dict[str, Any] = {"kind": "face"}
        self.french, self.scene, self.guest, self.asleep = False, "", False, False
        self.queue: list[dict[str, Any]] = []
        self.playing = -1
        self._status: Status | None = None
        self._mirrored = ""
        self._turn: asyncio.Task[str] | None = None
        self._listen: Done | None = None
        self._cut_in = False
        self._question: asyncio.Future[str] | None = None
        self._photos: dict[str, asyncio.Future[Photo]] = {}
        self._last_word = 0.0
        self._news: asyncio.Queue[tuple[str, str, bool]] = asyncio.Queue()
        self._tasks: set[asyncio.Task[Any]] = set()

    # -- starting and stopping --------------------------------------------------------------------

    async def start(self) -> None:
        self.tutor.install_starter()
        if not self.standby:
            await self.gateway.start()
            self.spawn(self._read_notes())
        self.spawn(self._clockwork())
        self.spawn(self._tell_news())

    async def stop(self) -> None:
        for task in [*self._tasks]:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        await self.gateway.stop()
        await self.http.aclose()

    async def _read_notes(self) -> None:
        while self.cfg.memory.notes_folder:
            count = await self.memory.learn_folder()
            if count:
                log.info("read %s pieces of notes", count)
            await asyncio.sleep(900)

    # The spare hub sleeps until the robot needs it: `awake` is False while the real one is connected.
    awake = True

    async def _clockwork(self) -> None:
        minute = -1
        while True:
            for tick in (self.planner.tick, self.drill.tick, self.watch.tick) if self.awake else ():
                try:
                    await tick()
                except Exception:
                    log.exception("%s stumbled", tick.__qualname__)
            if self.now().minute != minute:
                minute = self.now().minute
                self.publish_status()
            await asyncio.sleep(1)

    def spawn(self, work: Any) -> asyncio.Task[Any]:
        task = asyncio.get_running_loop().create_task(work)
        self._tasks.add(task)

        def done(t: asyncio.Task[Any]) -> None:
            self._tasks.discard(t)
            if not t.cancelled() and t.exception():
                log.error("something went wrong", exc_info=t.exception())

        task.add_done_callback(done)
        return task

    # -- small helpers everyone uses --------------------------------------------------------------

    def now(self) -> datetime:
        return datetime.now(self.cfg.tz)

    def send(self, message: Message) -> None:
        self.out(message)

    @property
    def connected(self) -> bool:
        return self.out is not _nobody

    def has_model(self) -> bool:
        return bool(self.brain.order())

    def quiet_now(self) -> bool:
        clock, start, end = self.now().strftime("%H:%M"), self.cfg.quiet.start, self.cfg.quiet.end
        return start <= clock or clock < end if start > end else start <= clock < end

    def someone_here(self) -> bool:
        return self.connected and (self.state.someone or time.monotonic() - self._last_word < 300)

    def busy(self) -> bool:
        return bool(self.turn_running() or self.approvals.pending or self._question or self.drill.now
                    or self.drill.offered or self.state.speaking or self.view["kind"] == "video"
                    or time.monotonic() - self._last_word < 8)

    def turn_running(self) -> bool:
        return self._turn is not None and not self._turn.done()

    # -- the robot's messages ---------------------------------------------------------------------

    def attach(self, out: Callable[[Message], None]) -> None:
        self.out = out

    def detach(self) -> None:
        """The link is gone. Whatever was waiting for a yes gets a no."""
        self.out = _nobody
        self.approvals.cancel()
        self.state = State()
        if self._question and not self._question.done():
            self._question.set_result("no")
        for photo in self._photos.values():
            if not photo.done():
                photo.set_result(Photo(req="", problem="The robot went away."))

    async def handle(self, m: FromRobot) -> None:
        self._cut_in = isinstance(m, Heard | Tap)
        match m:
            case Hello():
                self.greet()
            case Heard():
                await self.words(m.text, m.via, m.who)
            case Tap():
                self.tap(m)
            case Verdict():
                self.approvals.hear(m)
            case Photo():
                waiting = self._photos.pop(m.req, None)
                if waiting and not waiting.done():
                    waiting.set_result(m)
            case State():
                self.state = m
            case Sync():
                self.merge(m)
            case Ping():
                self.send(Pong(n=m.n))

    def greet(self) -> None:
        self.send(Welcome(hub="standby" if self.standby else "hub"))
        cards, reviews = self.tutor.export()
        self.send(Snapshot(cards=cards, reviews=reviews, reminders=self.store.all("SELECT * FROM reminders WHERE done=0"),
                           items=self.store.all("SELECT * FROM items WHERE done=0")))
        self._mirrored = iso(now_utc())
        self._status = None
        self.publish_status()
        self.send(View(kind=self.view["kind"], data={k: v for k, v in self.view.items() if k != "kind"}))

    def merge(self, m: Sync | Snapshot) -> None:
        """Take in work done on the other machine. The order doesn't matter, and twice is the same as once."""
        self.tutor.merge(m.cards, m.reviews)
        self.store.latest("reminders", m.reminders)
        self.store.latest("items", m.items)

    def changes(self, since: str) -> dict[str, list[dict[str, Any]]]:
        cards, reviews = self.tutor.export(since)
        return {"cards": cards, "reviews": reviews,
                "reminders": self.store.all("SELECT * FROM reminders WHERE changed>=?", since),
                "items": self.store.all("SELECT * FROM items WHERE changed>=?", since)}

    def _mirror(self) -> None:
        """Keep the robot's spare copy fresh, so it can carry on alone at any moment."""
        if self.standby or not self.connected or not self._mirrored:
            return
        since, self._mirrored = self._mirrored, iso(now_utc())
        new = self.changes(since)
        if any(new.values()):
            self.send(Snapshot(**new))

    def tap(self, m: Tap) -> None:
        self._last_word = time.monotonic()
        match m.do:
            case "wake":
                self.asleep = False
                self.interrupt()
                self.publish_status()
            case "stop":
                self.stop_everything()
            case "close":
                self.interrupt()
                self.drill.end()
                self.show_face()
                self.finish_turn()
            case "flip":
                self.drill.flip()
            case "rate":
                self.drill.rate(str(m.value))
            case "answer":
                if self._question and not self._question.done():
                    self._question.set_result(str(m.value))
                elif isinstance(m.value, int):
                    self.drill.answer(m.value)
            case "next":
                self.drill.next()
            case "replay":
                self.drill.replay()
            case "pop":
                if self.drill.offered:
                    self.drill.accept(m.value is True)
            case "cards":
                if not self.drill.start("", 20):
                    self.speak("Nothing is due, and today's new cards are done.")
            case "music":
                self.music(str(m.value))
            case "french":
                self.set_french(m.value is True)
            case "guest":
                self.set_guest(m.value is True)
            case "sleep":
                self.asleep = m.value is True
                self.publish_status()
            case "brain":
                with contextlib.suppress(ValueError):
                    self.brain.use(str(m.value))
                self.publish_status()

    # -- hearing ----------------------------------------------------------------------------------

    async def words(self, text: str, via: str = "voice", who: str = "") -> str:
        """The router. Simple things are handled here and now; the rest goes to a language model."""
        self._last_word = time.monotonic()
        self.asleep = False
        self.send(Caption(role="you", text=text))
        if self.approvals.pending:
            # The robot listens for the yes itself. Anything that reaches here can only change or stop it.
            self.approvals.hear(Verdict(id=self.approvals.pending.id, answer="change", words=text))
            return ""
        if self._question and not self._question.done():
            said = yes_or_no(text)
            self._question.set_result({True: "yes", False: "no", None: text}[said])
            self.finish_turn()
            return ""
        if STOP.match(text) and not self.drill.now:
            self.stop_everything()
            return ""
        if self.drill.offered:
            said = yes_or_no(text)
            if said is not None:
                self.drill.accept(said)
                return ""
            self.drill.offered = False
            self.show_face()
        if self.drill.hear(text):
            return ""
        if await quick.answer(self, text):
            self.store.note("quick", "ok")
            return ""
        return await self.ask_brain(text, via=via, who=who)

    def stop_everything(self) -> None:
        self.interrupt()
        self.send(Hush())
        self.music("pause")
        self.drill.end()
        self.show_face()
        self.finish_turn()

    # -- thinking ---------------------------------------------------------------------------------

    def interrupt(self) -> None:
        if self.turn_running():
            assert self._turn is not None
            self._turn.cancel()
            self.approvals.cancel()
            self.send(Hush())

    async def ask_brain(self, text: str, *, via: str = "voice", who: str = "", pictures: list[Picture] | None = None
                        ) -> str:
        """One question and its answer. A newer question replaces an unfinished one."""
        old = self._turn
        self.interrupt()
        if old is not None and not old.done():
            await asyncio.wait({old})
        effort = "deep" if THINK_HARD.search(text) else "study" if pictures or SCHOOL.search(text) else "chat"
        turn = Turn(text, self._situation(via, who), pictures or [], [], effort)
        self._turn = asyncio.get_running_loop().create_task(self._answer(turn))
        await asyncio.wait({self._turn})
        return "" if self._turn.cancelled() else self._turn.result()

    def _situation(self, via: str, who: str) -> str:
        notes = []
        if self.view["kind"] not in ("face", "text"):
            told = ("kind", "title", "question", "choices", "front", "back", "french")
            notes.append(f"On your screen: { {k: v for k, v in self.view.items() if k in told} }")
        if self.playing >= 0 and self.queue:
            notes.append(f"Music: {self.queue[self.playing]['title']}")
        if who:
            notes.append(f"This sounds like it came from {who}")
        elif self.state.people:
            notes.append(f"You can see: {', '.join(self.state.people)}")
        if self.french:
            notes.append("French practice is on: speak mostly French at their level"
                         + (f", in this scene: {self.scene}" if self.scene else ""))
        if via == "typed":
            notes.append("Typed, not spoken")
        if self.standby:
            notes.append("The homelab is away, so only a few tools work")
        return situation(self.now(), notes)

    async def _answer(self, turn: Turn) -> str:
        self.send(Thinking())
        self._listen = Done(listen=True, patience=self.cfg.speech.follow_up_seconds,
                            pause=self.cfg.speech.pause_ends_turn_seconds)
        speaker, heard = Speaker(), ""

        def emit(text: str) -> None:
            nonlocal heard
            heard += text
            for phrase in speaker.feed(text):
                self._say(phrase)
            self.send(Caption(role="buddy", text=for_screen(heard), final=False))

        began = time.monotonic()
        try:
            try:
                await self.brain.reply(turn, emit)
            except BrainError as exc:
                emit(exc.spoken)
                self.feel("sad")
            for phrase in speaker.close():
                self._say(phrase)
            if heard.strip():
                self.send(Caption(role="buddy", text=for_screen(heard)))
            return for_screen(heard)
        finally:
            self.store.note("turn", "ok" if heard else "empty", f"{time.monotonic() - began:.1f}s")
            if self.view["kind"] in ("video", "music"):
                self._listen = None
            self.publish_status()
            self.finish_turn()

    async def _permit(self, tool: Tool, args: dict[str, Any]) -> str:
        """While a stranger's words are in the conversation, a tool that changes things needs a finger."""
        if not self.brain.outside or args.get("invite") or args.get("may_edit"):
            return ""  # nothing suspicious, or it needs a slip of its own anyway
        payload = {"server": "buddy", "tool": tool.name, "args": args}
        verdict = await self.ask("hub", "tool.use", payload)
        if verdict.answer != "yes":
            return declined(verdict, tool.name)
        try:
            self.checker.check(verdict.token, "tool.use", payload)
        except NotApproved as exc:
            raise ToolProblem(f"Not done: {exc}.") from exc
        return ""

    async def ask(self, audience: str, scope: str, payload: dict[str, Any]) -> Verdict:
        if not self.connected:
            return Verdict(id="", answer="no")
        verdict = await self.approvals.ask(audience, scope, payload, list(self.brain.outside))
        self.store.note(scope, verdict.answer, audience)
        return verdict

    async def question(self, text: str, details: str = "") -> str:
        """A question from an agent. It gets words back, never a permission slip."""
        if self._question or not self.connected:
            return "no"
        self._question = asyncio.get_running_loop().create_future()
        self.show("ask", title=text, text=details)
        self.speak(text, listen=True, learning=True)
        try:
            return await asyncio.wait_for(self._question, 120)
        except TimeoutError:
            return "no"
        finally:
            self._question = None
            self.show_face()

    async def photo(self, why: str) -> Picture:
        """One picture from the camera. The robot shows that it is taking it."""
        if self.state.private:
            raise ToolProblem("Privacy is on, so the camera has no power.")
        req = new_id()
        self._photos[req] = asyncio.get_running_loop().create_future()
        self.send(Look(req=req, why=why))
        try:
            got = await asyncio.wait_for(self._photos[req], 25)
        except TimeoutError:
            raise ToolProblem("The camera didn't answer.") from None
        finally:
            self._photos.pop(req, None)
        if got.problem or not got.jpeg:
            raise ToolProblem(got.problem or "The camera gave no picture.")
        return Picture(base64.b64decode(got.jpeg))

    # -- speaking and showing ---------------------------------------------------------------------

    def _say(self, phrase: Phrase) -> None:
        text = re.sub(r"\s+/\s+", " ou " if phrase.lang == "fr" else " or ", phrase.text).strip()
        if not re.search(r"\w", text):
            return
        if self._cut_in:
            self._cut_in = False
            self.send(Hush())  # a new answer replaces the old one, it doesn't queue behind it
        self.send(Say(text=text[:2000], lang="fr" if phrase.lang == "fr" else "en"))

    def speak(self, what: str | list[Phrase], *, listen: bool = False, learning: bool = False) -> None:
        """Say something that didn't come from a language model. Learners get more time to answer."""
        speaker = Speaker()
        phrases = [*speaker.feed(what), *speaker.close()] if isinstance(what, str) else what
        for phrase in phrases:
            self._say(phrase)
        self.send(Caption(role="buddy", text=" ".join(p.text for p in phrases)))
        speech = self.cfg.speech
        self._listen = Done(listen=listen, patience=20 if learning else speech.follow_up_seconds,
                            pause=max(1.3, speech.pause_ends_turn_seconds) if learning else speech.pause_ends_turn_seconds)
        if not self.turn_running():
            self.finish_turn()

    def finish_turn(self) -> None:
        done, self._listen = self._listen or Done(), None
        self.send(done)

    def feel(self, name: str) -> None:
        self.send(Feel(name=name))

    def show(self, kind: str, **data: Any) -> None:
        self.view = {"kind": kind, **data}
        self.send(View(kind=kind, data=data))

    def show_from_tool(self, kind: str, data: dict[str, Any]) -> None:
        """A card from one of our own tool servers. It never replaces a study session."""
        if kind == "music":
            self.queue = data["tracks"]
            if data.get("shuffle"):
                random.shuffle(self.queue)
            self.playing = 0
            self._play()
        elif not self.drill.now:
            self.show(kind, **data)

    def show_face(self) -> None:
        self.show("face")

    def show_list(self, name: str) -> list[dict[str, Any]]:
        items = self.planner.items(name)
        self.show("list", title=name.capitalize(), empty="Nothing on it",
                  items=[{"text": i["text"], "id": i["id"]} for i in items])
        return items

    # -- music ------------------------------------------------------------------------------------

    def _play(self) -> None:
        track = self.queue[self.playing]
        self.send(Music(action="play", track=track, more=len(self.queue) - self.playing - 1))
        self.view = {"kind": "music", "title": track["title"]}

    def music(self, action: str) -> None:
        if not self.queue:
            return
        if action in ("next", "ended", "previous"):
            self.playing += -1 if action == "previous" else 1
            if 0 <= self.playing < len(self.queue):
                self._play()
                return
            action = "stop"
        if action == "stop":
            self.queue, self.playing = [], -1
            if self.view["kind"] == "music":
                self.show_face()
        if action == "resume":
            self.send(Music(action="play", track=None))
        elif action in ("pause", "stop"):
            self.send(Music(action=action))

    # -- modes and status -------------------------------------------------------------------------

    def set_french(self, on: bool, scene: str = "") -> None:
        self.french, self.scene = on, scene if on else ""
        self.publish_status()

    def set_guest(self, on: bool) -> None:
        if on != self.guest:
            self.guest = self.brain.guest = on
            self.brain.new_conversation()
            self.publish_status()

    def publish_status(self) -> None:
        waiting = self.planner.waiting("timer")[:3]
        coming = self.watch.next_event()
        status = Status(french=self.french, guest=self.guest, asleep=self.asleep, brain=self.brain.choice,
                        due_cards=self.tutor.stats()["due_now"],
                        timers=[{"text": t["text"], "due": t["due"]} for t in waiting],
                        next_event=f"{coming['title']}, {say_when(coming['start'], self.now())}"
                        if coming and not self.guest else "")
        if status != self._status:
            self._status = status
            self.send(status)
        self._mirror()

    # -- telling you things unasked ---------------------------------------------------------------

    async def announce(self, text: str, *, title: str = "", chime: bool = False, push: bool = False) -> None:
        """Say something when there is a good moment. `chime` marks what you asked to be told, so it may break quiet
        hours; everything else then waits silently on the screen."""
        silent = self.asleep or (self.quiet_now() and not chime)
        self.send(Toast(text=text[:400], title=title))
        if push or silent or not self.connected:
            self.spawn(self.push(text, title))
        if self.connected and not silent:
            await self._news.put((text, title, chime))

    async def push(self, text: str, title: str = "") -> None:
        if self.standby:
            return
        with contextlib.suppress(ToolProblem):
            await push(self._phone, text, title=title or "Desk Buddy")

    async def _tell_news(self) -> None:
        while True:
            text, _, chime = await self._news.get()
            for _ in range(600):
                if not self.busy() or (chime and not self.turn_running() and not self.approvals.pending):
                    break
                await asyncio.sleep(0.5)
            self._cut_in = False
            if chime:
                self.send(Chime())
            else:
                self.feel("perk")
            self.speak(text)

    def health(self) -> dict[str, Any]:
        return {"robot": self.connected, "servers": dict(self.gateway.state), "models": self.brain.available(),
                "spent_today_usd": round(self.brain.spent_today(), 3), "trouble": self.state.trouble}

