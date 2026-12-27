"""Which servers exist, and how to run one by itself."""

from __future__ import annotations

import hmac
from collections.abc import Callable
from pathlib import Path

from mcp.server import MCPServer
from starlette.types import ASGIApp, Receive, Scope, Send

from ..config import Config
from . import calendar, mail, media, messages, shopping, tutor, weather
from .base import Kit, kit

BUILDERS: dict[str, Callable[[Kit], MCPServer]] = {
    "calendar": calendar.build, "mail": mail.build, "messages": messages.build, "shopping": shopping.build,
    "media": media.build, "weather": weather.build, "tutor": tutor.build}


class OnlyWithKey:
    """A bearer token on every request, and no web pages."""

    def __init__(self, app: ASGIApp, key: str) -> None:
        self._app, self._key = app, key

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = {k.lower(): v for k, v in scope["headers"]}
            given = headers.get(b"authorization", b"").removeprefix(b"Bearer ").strip()
            if b"origin" in headers or not hmac.compare_digest(given, self._key.encode()):
                await send({"type": "http.response.start", "status": 401, "headers": []})
                await send({"type": "http.response.body", "body": b"A key is needed."})
                return
        await self._app(scope, receive, send)


def as_web_app(cfg: Config, name: str, public_key: str, key: str, folder: Path | None = None) -> ASGIApp:
    if len(key) < 24:
        raise SystemExit("Set SERVER_KEY to a long random value: openssl rand -hex 24")
    server = BUILDERS[name](kit(cfg, name, public_key, folder=folder))
    return OnlyWithKey(server.streamable_http_app(stateless_http=True, json_response=True, host="0.0.0.0"), key)  # noqa: S104
