from __future__ import annotations

import asyncio
import base64
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx2 as httpx
import pytest
import pytest_asyncio

from deskbuddy.approval import NotApproved, Signer
from deskbuddy.config import Config, Secrets
from deskbuddy.hub.app import Hub
from deskbuddy.hub.brain.base import Setup
from deskbuddy.protocol import Confirm, Done, Hello, Look, Message, Photo, Say, State, Verdict, View, from_hub
from deskbuddy.store import Store


class ScriptedTalk:
    """Stands in for a language model: a function decides what happens."""

    def __init__(self, script: Any, setup: Setup) -> None:
        self.script, self.setup = script, setup
        self.turns: list[Any] = []

    async def reply(self, turn: Any, emit: Any, run_tool: Any) -> str:
        self.turns.append(turn)
        return await self.script(turn, emit, run_tool) or ""


class Net:
    """A pretend internet. Tests add answers by host and path."""

    def __init__(self) -> None:
        self.asked: list[httpx.Request] = []
        self.answers: dict[str, Any] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        for start, answer in self.answers.items():
            if f"{request.method} {request.url.host}{request.url.path}".startswith(start):
                got = answer(request) if callable(answer) else answer
                return got if isinstance(got, httpx.Response) else httpx.Response(200, json=got)
        return httpx.Response(404, text="nothing here")


class FakeRobot:
    """The robot's side of the link, with a real signing key. It answers confirmations the way a test tells it to."""

    def __init__(self, hub: Hub, signer: Signer) -> None:
        self.hub, self.signer = hub, signer
        self.got: list[Message] = []
        self.answer = "none"  # none, yes, no, change
        self.via = "touch"
        self.asked: list[Confirm] = []
        self.jpeg = b"\xff\xd8 not really a picture"

    def receive(self, message: Message) -> None:
        message = from_hub(message.model_dump_json())  # what crosses the wire is what is checked
        self.got.append(message)
        if isinstance(message, Confirm):
            self.asked.append(message)
            if self.answer != "none":
                self.verdict(self.answer)
        if isinstance(message, Look):
            photo = Photo(req=message.req, jpeg=base64.b64encode(self.jpeg).decode())
            asyncio.get_running_loop().call_soon(lambda: self.hub.spawn(self.hub.handle(photo)))

    def verdict(self, answer: str, words: str = "") -> None:
        c = self.asked[-1]
        token = ""
        if answer == "yes":
            try:
                token = self.signer.sign(c.audience, c.scope, c.payload, self.via)
            except NotApproved:
                answer = "no"
        reply = Verdict(id=c.id, answer=answer, words=words, token=token)
        asyncio.get_running_loop().call_soon(lambda: self.hub.spawn(self.hub.handle(reply)))

    def all(self, kind: type) -> list[Any]:
        return [m for m in self.got if isinstance(m, kind)]

    @property
    def said(self) -> str:
        return " ".join(m.text for m in self.all(Say))

    @property
    def view(self) -> View:
        return self.all(View)[-1]

    @property
    def done(self) -> Done:
        return self.all(Done)[-1]

    def clear(self) -> None:
        self.got.clear()


@pytest.fixture
def folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("DESKBUDDY_CONFIG", str(tmp_path / "config"))
    monkeypatch.setenv("DESKBUDDY_DATA", str(tmp_path / "data"))
    for name in ("ANTHROPIC_API_KEY", "NTFY_TOPIC", "MATRIX_TOKEN", "BRIDGE_KEY", "JELLYFIN_KEY", "YOUTUBE_KEY"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "config" / "secrets").mkdir(parents=True)
    (tmp_path / "config" / "secrets" / "phone.env").write_text("NTFY_TOPIC=test-topic\n")
    return tmp_path


@pytest.fixture
def cfg() -> Config:
    return Config.model_validate({
        "you": {"name": "Sam", "timezone": "America/Chicago", "latitude": 41.9, "longitude": -87.6, "place": "Chicago"},
        "quiet": {"start": "00:00", "end": "00:00"},
        "servers": {"mail": {"enabled": True, "address": "sam@example.org", "important_senders": ["prof@school.edu"]},
                    "calendar": {"enabled": True, "feeds": {"school": "SCHOOL_LINK"}},
                    "media": {"jellyfin_url": "http://jellyfin.test"}},
        "agents": {"url": "http://bridge.test:8792"}})


@pytest.fixture
def net() -> Net:
    return Net()


@pytest.fixture
def signer(folders: Path) -> Signer:
    return Signer.load(folders / "robot" / "signing.pem")


@pytest_asyncio.fixture
async def hub(folders: Path, cfg: Config, net: Net, signer: Signer) -> AsyncIterator[Hub]:
    secrets = {"calendar": {"SCHOOL_LINK": "https://school.test/me.ics"},
               "mail": {"MAIL_PASSWORD": "x"}, "media": {"JELLYFIN_KEY": "k"}}
    made = Hub(cfg, Store(folders / "hub.db"), signer.public, folders / "hub",
               http=httpx.AsyncClient(transport=httpx.MockTransport(net)),
               secrets={k: Secrets(k, v) for k, v in secrets.items()})
    made.watch.tick = _nothing  # tests look at the watcher on its own
    await made.start()
    yield made
    await made.stop()


async def _nothing() -> None:
    pass


@pytest_asyncio.fixture
async def robot(hub: Hub, signer: Signer) -> FakeRobot:
    r = FakeRobot(hub, signer)
    hub.attach(r.receive)
    await hub.handle(Hello(device="buddy", public_key=signer.public))
    await hub.handle(State(someone=True))
    r.clear()
    return r


def script(hub: Hub, work: Any) -> list[ScriptedTalk]:
    talks: list[ScriptedTalk] = []

    def make(_name: str, setup: Setup) -> ScriptedTalk:
        talks.append(ScriptedTalk(work, setup))
        return talks[-1]

    hub.brain.make = make
    return talks


async def until(check: Any, seconds: float = 4) -> None:
    for _ in range(int(seconds / 0.01)):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("it never happened")


def free_port() -> int:
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])
