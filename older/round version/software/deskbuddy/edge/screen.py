"""The round screen: a small web server that only the robot's own browser may talk to.

A finger on this screen can approve things, so the door is narrow. It listens on this machine only, answers to no other
name, and the page must know a key that only this account can read. The key travels behind the # of the address, which
browsers never send to anyone, and a video playing inside the page can't see it.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import logging
import re
import secrets
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx2 as httpx
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from ..config import data_dir
from .robot import Robot

log = logging.getLogger(__name__)
UI = Path(__file__).parent / "ui"
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
          "img-src 'self' https: data:; media-src 'self'; connect-src 'self'; {frames}; base-uri 'none'; "
          "form-action 'none'; frame-ancestors {parents}")
MEDIA = re.compile(r"(song|art)/[0-9a-fA-F-]{32,36}")


def screen_key(path: Path | None = None) -> str:
    import os

    path = path or data_dir() / "screen.key"
    if not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(32))
    return path.read_text().strip()


class Screens:
    """The pages that are open. There is normally one."""

    def __init__(self) -> None:
        self._open: dict[WebSocket, asyncio.Queue[str]] = {}

    def add(self, ws: WebSocket) -> asyncio.Queue[str]:
        self._open[ws] = asyncio.Queue(maxsize=500)
        return self._open[ws]

    def drop(self, ws: WebSocket) -> None:
        self._open.pop(ws, None)

    def show(self, message: dict[str, Any]) -> None:
        raw = json.dumps(message, ensure_ascii=False)
        for queue in self._open.values():
            if queue.full():  # a screen that has fallen asleep mustn't hold up the robot
                queue.get_nowait()
            queue.put_nowait(raw)


def create(robot: Robot, *, key: str, port: int, hub: httpx.AsyncClient | None = None, room: Any = None) -> FastAPI:
    """`hub` fetches music from the hub. `room` is the simulator's, and is None on the real robot."""
    screens = Screens()
    robot.show = screens.show
    names = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @contextlib.asynccontextmanager
    async def life(_: FastAPI) -> AsyncIterator[None]:
        await robot.start()
        try:
            yield
        finally:
            await robot.stop()

    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def door(request: Request, go: Any) -> Response:
        if request.headers.get("host", "") not in names:
            return Response("wrong name", 421)
        if request.method not in ("GET", "HEAD") or request.headers.get("sec-fetch-site", "none") == "cross-site":
            return Response("not allowed", 403)
        reply: Response = await go(request)
        simulator = room is not None
        reply.headers["Content-Security-Policy"] = POLICY.format(
            frames="frame-src https://www.youtube-nocookie.com" + (" 'self'" if simulator else ""),
            parents="'self'" if simulator else "'none'")
        reply.headers["X-Content-Type-Options"] = "nosniff"
        # YouTube's player refuses to run when it can't see which site it is on. The # part is never included.
        reply.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        reply.headers.setdefault("Cache-Control", "no-cache")
        return reply

    @app.get("/")
    def face() -> Response:
        return FileResponse(UI / "index.html")

    @app.get("/sim")
    def simulator_page() -> Response:
        if room is None:
            raise HTTPException(404)
        return FileResponse(UI / "sim.html")

    @app.get("/timings")
    def timings() -> dict[str, Any]:
        """For `deskbuddy timings`: seconds from the end of your sentence, and the screen's frames a second."""
        return {"answers": list(robot.timings), "frames_per_second": list(robot.frame_rates)}

    app.mount("/ui", StaticFiles(directory=UI), name="ui")

    @app.websocket("/ws")
    async def screen(ws: WebSocket) -> None:
        origin = ws.headers.get("origin", "")
        if ws.headers.get("host", "") not in names or origin.removeprefix("http://") not in names:
            await ws.close(4403)
            return
        await ws.accept()
        try:
            first = json.loads(await asyncio.wait_for(ws.receive_text(), 5))
            if not hmac.compare_digest(str(first.get("key", "")).encode(), key.encode()):
                raise ValueError("wrong key")
        except (TimeoutError, ValueError, AttributeError, WebSocketDisconnect):
            with contextlib.suppress(RuntimeError):
                await ws.close(4401)
            return
        queue = screens.add(ws)
        for message in [*robot.screen_state(), {"t": "simulator", "on": room is not None}]:
            queue.put_nowait(json.dumps(message, ensure_ascii=False))

        async def outward() -> None:
            while True:
                await ws.send_text(await queue.get())

        sender = asyncio.create_task(outward())
        try:
            while True:
                raw = await ws.receive_text()
                try:
                    message = json.loads(raw) if len(raw) < 100_000 else {}
                    if room is not None and message.get("t") == "sim":
                        room.touched(message)
                    else:
                        robot.touched(message)
                except (ValueError, AttributeError, TypeError) as exc:
                    log.warning("the screen sent something odd: %s", exc)
        except WebSocketDisconnect:
            pass
        finally:
            sender.cancel()
            screens.drop(ws)

    @app.get("/media/{path:path}")
    async def media(path: str, request: Request) -> Response:
        """Songs and covers, from the hub. The hub's key stays on this side."""
        if hub is None or not MEDIA.fullmatch(path):
            raise HTTPException(404)
        headers = {"Range": request.headers["range"]} if "range" in request.headers else {}
        call = hub.stream("GET", f"/media/{path}", headers=headers)
        try:
            reply = await call.__aenter__()
        except httpx.HTTPError:
            raise HTTPException(502) from None

        async def through() -> AsyncIterator[bytes]:
            try:
                async for chunk in reply.aiter_bytes(65_536):
                    yield chunk
            finally:
                await call.__aexit__(None, None, None)

        keep = {k: v for k, v in reply.headers.items()
                if k.lower() in ("content-type", "content-range", "accept-ranges")}
        return StreamingResponse(through(), reply.status_code, headers=keep)

    return app
