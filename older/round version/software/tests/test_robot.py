"""The whole robot against a real hub, over a real encrypted link: talking, permission, privacy and losing the hub."""

from __future__ import annotations

import asyncio
import json
import time

import httpx2 as httpx
import numpy as np
import pytest
import pytest_asyncio
import uvicorn
import websockets
from conftest import free_port, script, until

from deskbuddy.approval import Checker, Signer
from deskbuddy.config import Hub as HubCfg
from deskbuddy.config import OpenAICompatible
from deskbuddy.edge import screen
from deskbuddy.edge.body import Body
from deskbuddy.edge.link import Link, trust
from deskbuddy.edge.motion import Neck
from deskbuddy.edge.reflexes import mood, reflex
from deskbuddy.edge.robot import Robot
from deskbuddy.hub.app import Hub
from deskbuddy.hub.server import certificate, create
from deskbuddy.protocol import Confirm, Done, Say, Snapshot
from deskbuddy.store import Store

KEYS = {"robot": "r" * 40, "agent": "a" * 40}


class Ears:
    """Only remembers what it was asked to do."""

    def __init__(self):
        self.listening, self.muted, self.opened = False, False, []

    def open(self, patience, pause):
        self.listening = True
        self.opened.append((patience, pause))

    def close(self): self.listening = False
    def start(self, _): ...
    def stop(self): ...


def make_robot(cfg, folder, signer, hub_url="", cert=""):
    cfg = cfg.model_copy(deep=True)
    cfg.brain.others = {"house": OpenAICompatible(base_url="http://house.test/v1", model="small", local=True)}
    cfg.hub = HubCfg(url=hub_url, certificate=str(cert), failover_seconds=1)
    folder.mkdir(parents=True, exist_ok=True)
    brain = Hub(cfg, Store(folder / "robot.db"), signer.public, folder, standby=bool(hub_url))
    robot = Robot(cfg, signer, brain, alone=not hub_url)
    robot.silent._rate = 400  # reads fast, so the tests don't wait
    robot.seen = []
    robot.show = robot.seen.append
    robot.ears = Ears()
    robot.body = Body(cfg.robot, Neck(cfg.robot.neck, None))
    if hub_url:
        robot.link = Link(cfg.hub, KEYS["robot"], hello=robot.hello, on_message=robot.receive, on_up=robot.on_up,
                          on_down=robot.on_down, on_trouble=robot.on_link_trouble, free=robot.spare_is_free)
    return robot


def shown(robot, kind):
    return [m for m in robot.seen if m["t"] == kind]


def said(robot):
    return " ".join(m["text"] for m in shown(robot, "caption") if m["role"] == "buddy" and m["final"])


@pytest_asyncio.fixture
async def alone(cfg, tmp_path, folders):
    robot = make_robot(cfg, tmp_path / "robot", Signer.load(tmp_path / "robot.key"))
    robot.brain.gateway.start = asyncio.sleep  # no tool servers needed here
    robot.brain.gateway.start = lambda: asyncio.sleep(0)
    await robot.start()
    yield robot
    await robot.stop()


# -- alone ----------------------------------------------------------------------------------------


async def test_a_question_an_answer_and_open_ears(alone):
    async def work(turn, emit, run):
        emit("Yes, it is. Anything else?")

    script(alone.brain, work)
    alone.transcribe = lambda sound: "Hey buddy, is it Saturday?"
    alone.on_sound(np.zeros(16_000))
    assert alone.mode() == "thinking"
    await until(lambda: alone.ears.opened)
    assert "Yes, it is." in said(alone) and alone.mode() == "listening"
    assert [m["name"] for m in shown(alone, "feel")] == ["nod"]
    assert [m["mode"] for m in shown(alone, "mode")][-3:] == ["thinking", "speaking", "listening"]


async def test_only_the_wake_phrase_keeps_listening(alone):
    alone.transcribe = lambda sound: "Hey buddy."
    alone.on_sound(np.zeros(1600))
    await until(lambda: alone.ears.opened)
    assert alone.mode() == "listening" and not said(alone)


async def test_volume_and_looking_away_need_no_hub(alone):
    alone.tell = lambda m: pytest.fail("the hub was bothered")
    alone.heard("Turn the volume to 40 percent.")
    assert alone.volume == 0.4
    alone.heard("louder please")
    assert abs(alone.volume - 0.55) < 1e-6
    alone.heard("stop looking at me")
    assert alone.body.attention.follow == "off"
    alone.heard("follow me")
    assert alone.body.attention.follow == "speaker"
    alone.heard("mute")
    assert alone.muted and alone.mouth is alone.silent
    alone.heard("unmute")
    assert not alone.muted


@pytest.mark.parametrize(("text", "do", "value"), [
    ("Volume seven.", "volume", 0.7), ("set the volume to sixty percent", "volume", 0.6), ("volume max", "volume", 1),
    ("good night", "sleep", 0), ("Can you turn it down?", "quieter", 0), ("what's the volume of a sphere", None, 0),
    ("look at the news", None, 0), ("mute the TV in the story", None, 0)])
def test_reflexes(text, do, value):
    got = reflex(text)
    assert (got.do if got else None) == do and (got is None or got.value == pytest.approx(value))


def test_moods():
    assert [mood(t) for t in ("Yes, at three.", "No, it's Tuesday.", "No problem.", "Sorry, I can't.", "Bravo !",
                              "Which one?", "The noon train.")] == ["nod", "shake", "", "sad", "happy", "curious", ""]


# -- permission -----------------------------------------------------------------------------------

LETTER = {"from": "sam@example.org", "to": ["ana@example.org"], "subject": "Lunch", "text": "At noon?"}
ORDER = {"items": [{"title": "Lamp", "quantity": 1, "limit": 20.0, "link": "https://www.amazon.com/s?k=lamp"}],
         "total": 20.0, "shop": "Amazon"}


async def ask(robot, scope, payload, careful=()):
    waiting = asyncio.create_task(robot.brain.approvals.ask("mail", scope, payload, list(careful)))
    await until(lambda: robot.pending is not None)
    return waiting


async def test_a_spoken_yes_signs_exactly_this_letter(alone):
    waiting = await ask(alone, "mail.send", LETTER)
    card = shown(alone, "confirm")[-1]
    assert card["title"] == "Send this email?" and card["body"] == "At noon?" and ("To", "ana@example.org") in card["lines"]
    await until(lambda: alone.ears.opened)
    alone.heard("Yes, send it.")
    verdict = await waiting
    checker = Checker("mail", alone.signer.public)
    assert checker.check(verdict.token, "mail.send", LETTER)["via"] == "voice"


async def test_yes_but_is_a_change_not_a_yes(alone):
    waiting = await ask(alone, "mail.send", LETTER)
    alone.heard("Yes but say one o'clock")
    verdict = await waiting
    assert verdict.answer == "change" and not verdict.token and "one o'clock" in verdict.words


@pytest.mark.parametrize(("scope", "payload", "careful"), [("shop.checkout", ORDER, []),
                                                          ("mail.send", LETTER, ["an email from Ana"])])
async def test_money_and_strangers_need_a_held_finger(alone, scope, payload, careful):
    waiting = await ask(alone, scope, payload, careful)
    assert shown(alone, "confirm")[-1]["hold"]
    alone.heard("yes")
    assert alone.pending and "finger" in said(alone)
    alone.touched({"t": "verdict", "id": alone.pending.id, "answer": "yes", "held": True})
    assert alone.pending  # too soon: that finger was already on its way
    alone._shown = time.monotonic() - 1
    alone.touched({"t": "verdict", "id": alone.pending.id, "answer": "yes"})
    assert alone.pending  # a tap isn't enough
    alone.touched({"t": "verdict", "id": "another", "answer": "yes", "held": True})
    assert alone.pending
    alone.touched({"t": "verdict", "id": alone.pending.id, "answer": "yes", "held": True})
    verdict = await waiting
    assert Checker("mail", alone.signer.public).check(verdict.token, scope, payload)["via"] == "touch"


async def test_a_scope_nobody_knows_is_refused(alone):
    alone.receive(Confirm(id="x", audience="hub", scope="bank.transfer", payload={"amount": 5}))
    assert alone.pending is None and not shown(alone, "confirm")


# -- privacy and sleep ----------------------------------------------------------------------------


async def test_the_privacy_switch(alone):
    alone.voice = type("Voice", (), {"quiet": alone.silent.quiet, "volume": 1, "hush": lambda s: None,
                                     "say": lambda s, p: pytest.fail("the speaker has no power")})()
    alone.set_private(True)
    assert alone.ears.muted and alone.body.mode == "private"
    alone.receive(Say(text="Your timer is done."))
    alone.receive(Done(listen=True))
    await until(lambda: alone.silent.quiet.is_set())
    assert not alone.ears.opened
    await until(lambda: alone.brain.state.private)
    with pytest.raises(Exception, match="no power"):
        await alone.brain.photo("homework")
    alone.set_private(False)
    assert not alone.ears.muted


async def test_sleeping(alone):
    alone.heard("Good night.")
    await until(lambda: alone.asleep)
    assert alone.body.neck.asleep and alone.mode() == "sleeping"
    alone.on_wake()
    await until(lambda: not alone.asleep)


# -- with a hub, and without ----------------------------------------------------------------------


class Server:
    def __init__(self, app, port, cert, key):
        self._make = lambda: uvicorn.Server(uvicorn.Config(app(), host="127.0.0.1", port=port, ssl_certfile=cert,
                                                           ssl_keyfile=key, log_level="error",
                                                           timeout_graceful_shutdown=1))

    async def up(self):
        self._server = self._make()
        self._task = asyncio.create_task(self._server.serve())
        await until(lambda: self._server.started)

    async def down(self):
        self._server.should_exit = True
        await self._task


@pytest_asyncio.fixture
async def pair(hub, cfg, signer, tmp_path, monkeypatch):
    """A hub in its server and a robot connected to it."""
    async def already(): ...
    monkeypatch.setattr(hub, "start", already)
    monkeypatch.setattr(hub, "stop", already)
    cert, key = certificate(tmp_path / "tls", ["127.0.0.1"])
    port = free_port()
    server = Server(lambda: create(hub, keys=KEYS), port, cert, key)
    robot = make_robot(cfg, tmp_path / "robot", signer, f"https://127.0.0.1:{port}", cert)
    await server.up()
    await robot.start()
    await until(lambda: robot.connected)
    yield hub, robot, server
    await robot.stop()
    await server.down()


async def test_the_hub_answers_while_it_is_there(pair):
    hub, robot, _ = pair

    async def work(turn, emit, run):
        emit("From the big one.")

    script(hub, work)
    assert not robot.brain.awake
    await until(lambda: robot.brain.store.one("SELECT COUNT(*) n FROM cards")["n"] > 100)  # it has its copy
    robot.heard("Who are you?")
    await until(lambda: "From the big one." in said(robot) and robot.ears.opened)


async def test_losing_the_hub_and_getting_it_back(pair):
    hub, robot, server = pair

    async def never(turn, emit, run):
        await asyncio.sleep(30)

    script(hub, never)
    await until(lambda: robot.brain.store.one("SELECT COUNT(*) n FROM cards")["n"] > 100)
    robot.heard("what time is it in the big model's opinion")
    await asyncio.sleep(0.1)

    async def spare(turn, emit, run):
        emit("Only me here now.")

    script(robot.brain, spare)
    began = time.monotonic()
    await server.down()
    await until(lambda: "Only me here now." in said(robot))  # the question wasn't lost
    assert time.monotonic() - began < 4 and robot.brain.awake and shown(robot, "link")[-1]["up"] is False

    robot.heard("set a timer for twenty minutes")
    robot.heard("add milk to my shopping list")
    await until(lambda: robot.brain.planner.items("shopping"))
    robot.touched({"t": "tap", "do": "cards"})
    await until(lambda: robot.view["kind"] == "card")
    robot.touched({"t": "tap", "do": "flip"})
    robot.touched({"t": "tap", "do": "rate", "value": "good"})
    await until(lambda: robot.brain.store.one("SELECT COUNT(*) n FROM reviews")["n"] == 1)
    robot.touched({"t": "tap", "do": "close"})

    await server.up()
    await until(lambda: robot.connected, 12)
    await until(lambda: hub.planner.items("shopping"))
    assert hub.store.one("SELECT COUNT(*) n FROM reviews")["n"] == 1
    assert hub.planner.waiting("timer") and not robot.brain.awake


async def test_a_silent_hub_is_noticed(cfg, signer, tmp_path, folders):
    """A pulled cable closes nothing. Only the silence gives it away."""
    async def dead(ws):
        await ws.recv()
        await ws.send('{"t": "welcome"}')
        await ws.wait_closed()

    port = free_port()
    async with websockets.serve(dead, "127.0.0.1", port):
        robot = make_robot(cfg, tmp_path / "r", signer, f"http://127.0.0.1:{port}")
        await robot.start()
        await until(lambda: robot.connected)
        began = time.monotonic()
        await until(lambda: not robot.connected)
        assert time.monotonic() - began < 2 and robot.brain.awake
        await robot.stop()


async def test_stopping_while_the_link_is_falling_apart():
    """The hub goes and the robot is switched off in the same moment. It once went on trying for ever."""
    tidying = asyncio.Event()

    class Gone:
        def __aiter__(self): return self

        async def __anext__(self):
            await asyncio.sleep(0.5)
            raise StopAsyncIteration

        async def send(self, _):
            try:
                await asyncio.sleep(30)
            finally:
                tidying.set()
                await asyncio.sleep(0.1)

    link = Link(HubCfg(url="http://127.0.0.1:1", failover_seconds=1), KEYS["robot"], hello=list, on_message=print,
                on_up=print, on_down=print, on_trouble=print, free=lambda: asyncio.sleep(0))
    talk = asyncio.create_task(link._talk(Gone()))
    await tidying.wait()
    talk.cancel()
    with pytest.raises(asyncio.CancelledError):
        await talk


def test_a_far_hub_needs_encryption():
    with pytest.raises(ValueError, match="https"):
        trust(HubCfg(url="http://192.168.1.5:8790"))


async def test_the_spare_does_not_undo_newer_work(alone):
    alone.brain.awake = False
    alone.receive(Snapshot(items=[{"id": "a", "list": "shopping", "text": "eggs", "done": 0,
                                   "changed": "2026-01-01T00:00:00.000000Z"}]))
    assert alone.brain.planner.items("shopping")[0]["text"] == "eggs"


# -- the screen's door ----------------------------------------------------------------------------


@pytest_asyncio.fixture
async def page(cfg, tmp_path, folders):
    robot = make_robot(cfg, tmp_path / "robot", Signer.load(tmp_path / "robot.key"))
    robot.brain.gateway.start = lambda: asyncio.sleep(0)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(screen.create(robot, key="s" * 40, port=port), port=port, log_level="error",
                                           timeout_graceful_shutdown=1))
    task = asyncio.create_task(server.serve())
    await until(lambda: server.started)
    yield robot, port
    server.should_exit = True
    await task


def open_page(port, origin=None, **extra):
    return websockets.connect(f"ws://127.0.0.1:{port}/ws", origin=origin or f"http://127.0.0.1:{port}", **extra)


async def test_the_screen_gets_everything_and_can_tap(page):
    robot, port = page
    async with open_page(port) as ws:
        await ws.send(json.dumps({"key": "s" * 40}))
        kinds = {json.loads(await ws.recv())["t"] for _ in range(8)}
        assert kinds == {"mode", "private", "link", "night", "volume", "status", "view", "simulator"}
        await ws.send('{"t": "tap", "do": "explode"}')
        await ws.send('not json')
        await ws.send('{"t": "volume", "level": 0.3}')
        await until(lambda: robot.volume == 0.3)


async def test_strangers_get_no_screen(page):
    _, port = page
    with pytest.raises(websockets.InvalidStatus):
        async with open_page(port, origin="https://evil.example"):
            pass
    async with open_page(port) as ws:
        await ws.send('{"key": "guess"}')
        with pytest.raises(websockets.ConnectionClosed):
            await ws.recv()
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as client:
        assert (await client.get("/", headers={"Host": "rebind.example"})).status_code == 421
        assert (await client.post("/", content=b"")).status_code == 403
        assert (await client.get("/sim")).status_code == 404
        assert (await client.get("/media/song/../../keys")).status_code == 404


async def test_a_speaking_exercise_gets_a_second_hearing(alone):
    """Three short French words can sound like English to the recogniser. It listens twice before it says "wrong"."""
    asked = []

    def hear(sound, lang=""):
        asked.append(lang)
        return "À demain." if lang == "fr" else "I demon."

    alone.transcribe = hear
    heard = []
    alone.heard = lambda text, via="voice": heard.append(text)
    alone.view = {"kind": "say", "data": {"french": "à demain", "score": None}}
    await alone._understand(np.zeros(1600, np.float32))
    alone.view = {"kind": "face", "data": {}}
    await alone._understand(np.zeros(1600, np.float32))
    assert heard == ["À demain.", "I demon."] and asked == ["", "fr", ""]
