"""The hub's one network door.

  /link                      the robot's WebSocket (key: robot)
  /v1/audio/...              speech in OpenAI's format, so any client or server can be swapped in (key: robot)
  /media/...                 music and cover art, passed through so the Jellyfin key stays here (key: robot)
  /mcp                       the door for Claude Code, Codex and other agents (key: agent)
  /healthz                   is it up? (key: either)

Every request needs a key, even from this machine, because any program or web page can reach a local port. Nothing here
is meant for a browser, so a request that carries an Origin is refused outright.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import ipaddress
import logging
import re
import ssl
from collections.abc import AsyncIterator, Callable
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx2 as httpx
import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.types import ASGIApp, Receive, Scope, Send

from ..config import Secrets, link_keys
from ..protocol import MAX_MESSAGE, VERSION, Hello, Message, from_robot
from ..speech.listen import as_wav, at_16k, from_wav
from ..speech_text import Phrase
from .app import Hub
from .door import agent_door

log = logging.getLogger(__name__)
LARGEST_SOUND = 8 * 1024 * 1024  # four minutes at 16 kHz


def host_allowed(host: str, names: list[str]) -> bool:
    """Only this machine's own names. It stops a web page that points its own name at your network."""
    name = (urlsplit(f"//{host}").hostname or "").lower()
    if name in {"localhost", *(n.lower() for n in names)}:
        return True
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True


class Guard:
    """Checks every request and WebSocket before anything else sees it."""

    def __init__(self, app: ASGIApp, names: list[str], keys: dict[str, str]) -> None:
        self._app, self._names, self._keys = app, names, keys

    def role(self, key: str) -> str:
        found = ""
        for role, real in self._keys.items():
            if real and hmac.compare_digest(key.encode(), real.encode()):
                found = role
        return found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        role = self.role(headers.get("authorization", "").removeprefix("Bearer ").strip())
        path = scope["path"]
        if not host_allowed(headers.get("host", ""), self._names):
            await self._refuse(scope, send, 421, "The hub doesn't answer to that name. Add it under hub: names.")
        elif "origin" in headers:
            await self._refuse(scope, send, 403, "Web pages are refused.")
        elif not ((role == "robot" and not path.startswith("/mcp"))
                  or (role == "agent" and (path.startswith("/mcp") or path == "/healthz"))):
            await self._refuse(scope, send, 401, "A key is needed.")
        else:
            await self._app(scope, receive, send)

    @staticmethod
    async def _refuse(scope: Scope, send: Send, status: int, why: str) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4000 + status % 1000, "reason": why})
            return
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
        await send({"type": "http.response.body", "body": why.encode()})


class Speak(BaseModel):
    """The fields of OpenAI's /v1/audio/speech that matter here."""

    input: str = Field(min_length=1, max_length=2000)
    model: str = ""
    voice: str = "buddy-en"
    speed: float = Field(1.0, ge=0.25, le=4)
    response_format: Literal["wav"] = "wav"


Hear = Callable[[np.ndarray, str], str]
Make = Callable[[Phrase], tuple[np.ndarray, int]]


def create(hub: Hub, *, keys: dict[str, str] | None = None, hear: Hear | None = None, make: Make | None = None
           ) -> ASGIApp:
    keys = keys or link_keys()
    door = agent_door(hub)
    door_app = door.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                        transport_security=None, host="0.0.0.0")  # noqa: S104 (Guard checks names)
    hearing, speaking = asyncio.Lock(), asyncio.Lock()  # one at a time: the models use every core they are given
    link: list[WebSocket] = []

    @contextlib.asynccontextmanager
    async def life(_: FastAPI) -> AsyncIterator[None]:
        async with door.session_manager.run():
            await hub.start()
            try:
                yield
            finally:
                await hub.stop()

    api = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)

    @api.get("/healthz")
    def health() -> dict[str, Any]:
        return {"ok": True, **hub.health()}

    # -- the robot --------------------------------------------------------------------------------

    @api.websocket("/link")
    async def robot(ws: WebSocket) -> None:
        await ws.accept()
        try:
            hello = from_robot(await asyncio.wait_for(ws.receive_text(), 10))
        except (TimeoutError, ValidationError, WebSocketDisconnect):
            await ws.close(4400, "say hello first")
            return
        if not isinstance(hello, Hello) or hello.v != VERSION:
            await ws.close(4409, "the robot and the hub have different versions")
            return
        if hello.public_key != hub.robot_key:
            # The key was exchanged once, by hand, with `deskbuddy pair`. The link can't replace it.
            log.warning("a robot with an unknown signing key was turned away")
            await ws.close(4403, "this hub is paired with another robot")
            return
        for old in link[:]:
            with contextlib.suppress(RuntimeError):
                await old.close(4408, "replaced by a newer connection")
        link[:] = [ws]
        queue: asyncio.Queue[Message] = asyncio.Queue(maxsize=2000)

        async def outward() -> None:
            while True:
                await ws.send_text((await queue.get()).model_dump_json())

        sender = asyncio.create_task(outward())
        hub.attach(queue.put_nowait)
        try:
            await hub.handle(hello)
            while True:
                raw = await ws.receive_text()
                if len(raw) > MAX_MESSAGE:
                    await ws.close(4413, "too big")
                    break
                try:
                    message = from_robot(raw)
                except ValidationError as exc:
                    log.warning("the robot sent something odd: %s", exc.errors()[0]["msg"])
                    continue
                # In the background: a verdict must get through while a question is still being answered.
                hub.spawn(hub.handle(message))
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            sender.cancel()
            if link and link[0] is ws:
                link.clear()
                hub.detach()

    # -- speech -----------------------------------------------------------------------------------

    @api.post("/v1/audio/transcriptions")
    async def transcriptions(request: Request) -> dict[str, str]:
        if hear is None:
            raise HTTPException(503, "This hub has no listening model.")
        size = int(request.headers.get("content-length") or -1)
        if not 0 <= size <= LARGEST_SOUND:
            raise HTTPException(413, "That recording is too long.")
        async with request.form() as form:
            file = form.get("file")
            if file is None or isinstance(file, str):
                raise HTTPException(400, "Send a WAV file as `file`.")
            raw = await file.read()
            lang = "fr" if form.get("language") == "fr" else ""
        try:
            sound = at_16k(*from_wav(raw))
        except Exception:
            raise HTTPException(400, "Only 16-bit WAV is understood.") from None
        async with hearing:
            return {"text": await asyncio.to_thread(hear, sound, lang)}

    @api.post("/v1/audio/speech")
    async def speech(body: Speak) -> Response:
        if make is None:
            raise HTTPException(503, "This hub has no speaking model.")
        phrase = Phrase(body.input, "fr" if body.voice.endswith("-fr") else "en")
        async with speaking:
            samples, rate = await asyncio.to_thread(make, phrase)
        return Response(as_wav(samples, rate), media_type="audio/wav")

    # -- music ------------------------------------------------------------------------------------

    @api.get("/media/{kind}/{item}")
    async def media(kind: Literal["song", "art"], item: str, request: Request) -> Response:
        cfg = hub.cfg.servers.media
        if not cfg.jellyfin_url or not re.fullmatch(r"[0-9a-fA-F-]{32,36}", item):
            raise HTTPException(404)
        key = (hub.secrets.get("media") or Secrets("media")).get("JELLYFIN_KEY")
        headers = {"Authorization": f'MediaBrowser Token="{key}"'}
        if "range" in request.headers:
            headers["Range"] = request.headers["range"]
        base = cfg.jellyfin_url.rstrip("/")
        url = f"{base}/Audio/{item}/universal" if kind == "song" else f"{base}/Items/{item}/Images/Primary"
        params = ({"container": "mp3,aac,m4a|aac,flac,webma,webm|webma,wav,ogg", "audioCodec": "aac",
                   "transcodingContainer": "ts", "transcodingProtocol": "http"} if kind == "song"
                  else {"maxWidth": "500", "quality": "85"})
        call = hub.http.stream("GET", url, params=params, headers=headers, timeout=httpx.Timeout(20, read=None))
        reply = await call.__aenter__()

        async def through() -> AsyncIterator[bytes]:
            try:
                async for chunk in reply.aiter_bytes(65_536):
                    yield chunk
            finally:
                await call.__aexit__(None, None, None)

        keep = {k: v for k, v in reply.headers.items() if k.lower() in ("content-type", "content-range",
                                                                        "accept-ranges")}
        return StreamingResponse(through(), reply.status_code, headers=keep)

    api.mount("/", door_app)
    return Guard(api, hub.cfg.hub.names, keys)


# -- the hub's own certificate --------------------------------------------------------------------


def certificate(folder: Path, names: list[str]) -> tuple[Path, Path]:
    """A certificate the hub signs itself. `deskbuddy pair` copies it to the robot, which then trusts only this one."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    from ..store import now_utc

    cert_path, key_path = folder / "hub.crt", folder / "hub.key"
    if cert_path.exists() and key_path.exists():
        return cert_path, key_path
    import os

    key = ec.generate_private_key(ec.SECP256R1())
    who = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, names[0])])
    alternatives: list[x509.GeneralName] = [x509.DNSName("localhost")]
    for name in names:
        try:
            alternatives.append(x509.IPAddress(ipaddress.ip_address(name)))
        except ValueError:
            alternatives.append(x509.DNSName(name))
    cert = (x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now_utc() - timedelta(days=1))
            .not_valid_after(now_utc() + timedelta(days=3650))
            .add_extension(x509.SubjectAlternativeName(alternatives), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .sign(key, hashes.SHA256()))
    folder.mkdir(parents=True, exist_ok=True)
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def trust_only(certificate: Path) -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=str(certificate))
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    return context
