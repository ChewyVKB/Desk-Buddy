"""The robot's end of the line to the hub. It reconnects by itself, and says quickly when the hub has gone quiet."""

from __future__ import annotations

import asyncio
import logging
import ssl
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import urlsplit

import websockets
from pydantic import ValidationError

from ..config import Hub
from ..hub.server import trust_only
from ..protocol import MAX_MESSAGE, FromHub, FromRobot, Ping, Pong, from_hub

log = logging.getLogger(__name__)
REFUSED = {4400: "The hub didn't understand me.", 4403: "This hub is paired with another robot.",
           4408: "Another robot took my place at the hub.", 4409: "The hub and I have different versions.",
           4401: "The hub doesn't know my key. Run `deskbuddy pair` again."}


def trust(cfg: Hub) -> ssl.SSLContext | bool:
    """How to check the hub's identity. Plain http is only for a hub on this same machine."""
    parts = urlsplit(cfg.url)
    if parts.scheme == "http":
        if parts.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("hub: url must start with https:// unless the hub is on this machine")
        return False
    return trust_only(Path(cfg.certificate).expanduser()) if cfg.certificate else True


class Link:
    def __init__(self, cfg: Hub, key: str, *, hello: Callable[[], list[FromRobot]],
                 on_message: Callable[[FromHub], None], on_up: Callable[[], None], on_down: Callable[[], None],
                 on_trouble: Callable[[str], None], free: Callable[[], Awaitable[None]]) -> None:
        self._cfg, self._key = cfg, key
        self._hello, self._on_message, self._on_up, self._on_down = hello, on_message, on_up, on_down
        self._on_trouble, self._free = on_trouble, free
        self._out: asyncio.Queue[FromRobot] = asyncio.Queue(maxsize=2000)
        self._last = 0.0
        self.up = False

    def send(self, message: FromRobot) -> None:
        if self.up:
            self._out.put_nowait(message)

    async def run(self) -> None:
        wait = 1.0
        parts = urlsplit(self._cfg.url)
        address = f"{'wss' if parts.scheme == 'https' else 'ws'}://{parts.netloc}/link"
        checked = trust(self._cfg)
        while True:
            # Coming back never cuts a conversation with the spare hub in half.
            await self._free()
            problem = ""
            try:
                async with websockets.connect(
                        address, ssl=checked if isinstance(checked, ssl.SSLContext) else None, open_timeout=3,
                        close_timeout=1, ping_interval=None, max_size=MAX_MESSAGE * 4,
                        additional_headers={"Authorization": f"Bearer {self._key}"}) as ws:
                    await self._talk(ws)
                    wait = 1.0
            except websockets.InvalidStatus as exc:
                problem = f"The hub refused me (error {exc.response.status_code}). Run `deskbuddy pair` again."
            except websockets.ConnectionClosed as exc:
                problem = REFUSED.get(exc.rcvd.code, "") if exc.rcvd else ""
            except (OSError, TimeoutError, websockets.WebSocketException) as exc:
                log.debug("no hub: %s", exc)
            finally:
                if self.up:
                    self.up = False
                    self._on_down()
            self._on_trouble(problem)
            await asyncio.sleep(wait)
            wait = min(15.0, wait * 1.6)

    async def _talk(self, ws: websockets.ClientConnection) -> None:
        self._out = asyncio.Queue(maxsize=2000)
        for greeting in self._hello():
            await ws.send(greeting.model_dump_json())
        self._last = time.monotonic()
        jobs = [asyncio.create_task(self._send(ws)), asyncio.create_task(self._pulse(ws))]
        try:
            async for raw in ws:
                self._last = time.monotonic()
                try:
                    message = from_hub(raw)
                except ValidationError as exc:
                    log.warning("the hub sent something odd: %s", exc.errors()[0]["msg"])
                    continue
                if message.t == "welcome":
                    # Only now is it certain: right key, right version, right robot.
                    self.up = True
                    self._on_up()
                    self._on_trouble("")
                if not isinstance(message, Pong):
                    self._on_message(message)
        finally:
            for job in jobs:
                job.cancel()
            # Nothing is caught here: a "stop" that arrives during this wait is meant for the whole link.
            await asyncio.gather(*jobs, return_exceptions=True)

    async def _send(self, ws: websockets.ClientConnection) -> None:
        while True:
            await ws.send((await self._out.get()).model_dump_json())

    async def _pulse(self, ws: websockets.ClientConnection) -> None:
        """A cable that was pulled doesn't close a connection. So it asks often, and silence means gone."""
        every = self._cfg.failover_seconds / 3
        while True:
            await asyncio.sleep(every)
            if time.monotonic() - self._last > self._cfg.failover_seconds:
                log.warning("the hub has been silent for %.1f s", time.monotonic() - self._last)
                if self.up:
                    self.up = False
                    self._on_down()
                ws.transport.abort()
                return
            await ws.send(Ping().model_dump_json())
