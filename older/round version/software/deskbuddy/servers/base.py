"""What every tool server shares: its own secrets, its own check of permission slips, and how it answers."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any

import httpx2 as httpx
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from ..approval import Checker, NotApproved, Used
from ..config import Config, Secrets, data_dir
from ..problem import ToolProblem

log = logging.getLogger(__name__)

# Keys in a message's `_meta`, the place the Model Context Protocol keeps for extras like these.
SLIP = "deskbuddy.dev/approval"
NEEDED = "deskbuddy.dev/approval-required"
VIEW = "deskbuddy.dev/view"
OUTSIDE = "deskbuddy.dev/untrusted"

READS = ToolAnnotations(read_only_hint=True, open_world_hint=False)
READS_OUTSIDE = ToolAnnotations(read_only_hint=True, open_world_hint=True)
CHANGES = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
SENDS = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True)


@dataclass
class Kit:
    """What a server is given. It never sees another server's secrets."""

    cfg: Config
    name: str
    secrets: Secrets
    http: httpx.AsyncClient
    checker: Checker
    folder: Path
    clock: Callable[[], datetime] | None = None
    closing: list[Callable[[], Awaitable[None]]] = field(default_factory=list)

    def now(self) -> datetime:
        return self.clock() if self.clock else datetime.now(self.cfg.tz)

    def slip(self, ctx: Context, scope: str, payload: dict[str, Any]) -> CallToolResult | None:
        """None when the robot approved exactly this payload. Otherwise the answer that asks for approval."""
        meta = ctx.request_context.meta or {}
        token = meta.get(SLIP)
        if not isinstance(token, str) or not token:
            return CallToolResult(
                content=[TextContent(type="text", text="Not done yet: this needs the person's approval.")],
                _meta={NEEDED: {"audience": self.checker.audience, "scope": scope, "payload": payload}})
        try:
            self.checker.check(token, scope, payload)
        except NotApproved as exc:
            log.warning("%s: a slip for %s was refused: %s", self.name, scope, exc)
            raise ToolProblem(f"Not done: {exc}.") from exc
        return None

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        host = httpx.URL(url).host
        try:
            reply = await self.http.get(url, follow_redirects=True, **kwargs)
            reply.raise_for_status()
            return reply.json()
        except httpx.HTTPStatusError as exc:
            raise ToolProblem(f"{host} answered with an error ({exc.response.status_code}).") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ToolProblem(f"{host} can't be reached right now.") from exc


def kit(cfg: Config, name: str, public_key: str, http: httpx.AsyncClient | None = None, folder: Path | None = None,
        secrets: Secrets | None = None) -> Kit:
    folder = folder or data_dir() / "servers"
    folder.mkdir(parents=True, exist_ok=True)
    return Kit(cfg, name, secrets or Secrets(name), http or httpx.AsyncClient(
        timeout=20, headers={"User-Agent": "DeskBuddy/1.0"}),
        Checker(name, public_key, Used(folder / f"{name}-slips.db")), folder)


def answer(value: Any, *, view: tuple[str, dict[str, Any]] | None = None, outside: str = "") -> CallToolResult:
    """A tool's answer. `view` puts a card on the robot's screen; `outside` marks words written by strangers."""
    meta: dict[str, Any] = {}
    if view:
        meta[VIEW] = {"kind": view[0], "data": view[1]}
    if outside:
        meta[OUTSIDE] = outside
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return CallToolResult(content=[TextContent(type="text", text=text)], _meta=meta or None)


def plain_errors(fn: Callable[..., Awaitable[CallToolResult]]) -> Callable[..., Awaitable[CallToolResult]]:
    """A ToolProblem becomes a readable refusal. Anything else is logged here and stays vague outside."""

    @wraps(fn)
    async def inner(*args: Any, **kwargs: Any) -> CallToolResult:
        try:
            return await fn(*args, **kwargs)
        except ToolProblem as exc:
            text = str(exc)
        except Exception as exc:
            log.exception("%s failed", fn.__name__)
            text = f"That failed ({type(exc).__name__}). The details are in the server's log."
        return CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)

    return inner


def new_server(name: str, about: str) -> MCPServer:
    return MCPServer(name, version="1.0.0", instructions=about, log_level="WARNING")
