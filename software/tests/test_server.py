"""The hub's network door: who may come in, and a robot that talks to it over a real WebSocket."""

from __future__ import annotations

import asyncio
import contextlib
import socket

import httpx2 as httpx
import numpy as np
import pytest
import pytest_asyncio
import uvicorn
import websockets
from conftest import script, until
from mcp import Client

from deskbuddy.hub.server import certificate, create, trust_only
from deskbuddy.protocol import Heard, Hello, Ping, from_hub
from deskbuddy.speech.listen import as_wav

KEYS = {"robot": "r" * 40, "agent": "a" * 40}


@pytest_asyncio.fixture
async def door(hub, folders, monkeypatch):
    """A real server with a real certificate, on a free port."""
    async def already(): ...
    monkeypatch.setattr(hub, "start", already)
    monkeypatch.setattr(hub, "stop", already)
    cert, key = certificate(folders / "tls", ["buddy-hub.local", "127.0.0.1"])
    tone = np.sin(np.arange(4410) / 9).astype(np.float32) / 3
    app = create(hub, keys=KEYS, hear=lambda s, lang: f"{len(s)} samples{lang and ' in ' + lang}",
                 make=lambda p: (tone, 44_100))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, port=port, ssl_certfile=cert, ssl_keyfile=key, log_level="error"))
    task = asyncio.create_task(server.serve())
    await until(lambda: server.started)
    yield f"127.0.0.1:{port}", trust_only(cert)
    server.should_exit = True
    await task


def bearer(role):
    return {"Authorization": f"Bearer {KEYS[role]}"}


async def test_keys_names_and_origins(door):
    where, trust = door
    async with httpx.AsyncClient(verify=trust, base_url=f"https://{where}") as client:
        assert (await client.get("/healthz")).status_code == 401
        assert (await client.get("/healthz", headers=bearer("agent"))).json()["ok"]
        assert (await client.get("/healthz", headers={**bearer("robot"), "Origin": "https://x.y"})).status_code == 403
        assert (await client.get("/healthz", headers={**bearer("robot"), "Host": "rebind.evil"})).status_code == 421
        assert (await client.post("/v1/audio/speech", json={"input": "x"}, headers=bearer("agent"))).status_code == 401
        assert (await client.post("/mcp", json={}, headers=bearer("robot"))).status_code == 401


async def test_only_the_paired_certificate_is_trusted(door, folders):
    where, _ = door
    other, _ = certificate(folders / "somebody-else", ["127.0.0.1"])
    async with httpx.AsyncClient(verify=trust_only(other)) as client:
        with pytest.raises(httpx.ConnectError):
            await client.get(f"https://{where}/healthz")


async def test_speech_in_openais_format(door):
    where, trust = door
    async with httpx.AsyncClient(verify=trust, base_url=f"https://{where}/v1/", headers=bearer("robot")) as client:
        wav = as_wav(np.zeros(8000, np.float32), 8000)
        heard = await client.post("audio/transcriptions", data={"model": "any"}, files={"file": ("a.wav", wav)})
        assert abs(int(heard.json()["text"].split()[0]) - 16_000) <= 2  # one second, now at 16 kHz
        said = await client.post("audio/speech", json={"model": "any", "input": "Bonjour", "voice": "buddy-fr"})
        assert said.content[:4] == b"RIFF" and said.headers["content-type"] == "audio/wav"
        bad = await client.post("audio/transcriptions", files={"file": ("a.wav", b"not a wav")})
        assert bad.status_code == 400


@contextlib.asynccontextmanager
async def connect(door, signer, key=KEYS["robot"], public=""):
    where, trust = door
    async with websockets.connect(f"wss://{where}/link", ssl=trust,
                                  additional_headers={"Authorization": f"Bearer {key}"}) as ws:
        await ws.send(Hello(device="buddy", public_key=public or signer.public).model_dump_json())
        yield ws


async def hear_until(ws, kind):
    async with asyncio.timeout(5):
        while True:
            m = from_hub(await ws.recv())
            if m.t == kind:
                return m


async def test_a_robot_talks_over_the_link(door, hub, signer):
    async def work(turn, emit, run):
        emit("Hello there.")

    script(hub, work)
    async with connect(door, signer) as ws:
        assert (await hear_until(ws, "welcome")).hub == "hub"
        assert (await hear_until(ws, "snapshot")).cards
        await ws.send(Heard(text="Hi!").model_dump_json())
        assert (await hear_until(ws, "say")).text == "Hello there."
        await ws.send('{"t": "heard", "text": 5, "junk": 1}')  # nonsense is dropped, the link lives on
        await ws.send(Ping(n=7).model_dump_json())
        assert (await hear_until(ws, "pong")).n == 7
    await until(lambda: not hub.connected)


async def test_a_robot_with_another_signing_key_is_turned_away(door, signer):
    async with connect(door, signer, public="A" * 43) as ws:
        with pytest.raises(websockets.ConnectionClosed) as closed:
            await ws.recv()
        assert closed.value.rcvd.code == 4403


async def test_no_key_no_link(door, signer):
    with pytest.raises(websockets.InvalidStatus):
        async with connect(door, signer, key="wrong"):
            pass


async def test_an_agent_at_its_own_door(hub, robot):
    from deskbuddy.hub.door import agent_door

    async with Client(agent_door(hub)) as agent:
        assert {t.name for t in (await agent.list_tools()).tools} == {
            "say", "show", "ask", "remind", "add_flashcards", "status"}
        hub._last_word = -99.0
        await agent.call_tool("say", {"text": "The build passed."})
        await until(lambda: "The build passed." in robot.said)
        await agent.call_tool("remind", {"text": "stretch", "in_minutes": 30})
        assert hub.planner.waiting("reminder")[0]["text"] == "stretch"
