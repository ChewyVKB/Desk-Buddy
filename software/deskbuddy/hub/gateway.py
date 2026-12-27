"""The door between the language model and the tool servers.

It carries three things the model never handles itself: permission slips, cards for the screen, and the warning that a
stranger wrote something. It treats the servers that come with Desk Buddy and any others differently: the others can't
show cards, all their words count as a stranger's, and each of their tools needs a finger unless you listed it.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import re
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, Any

import httpx2 as httpx
from mcp import Client

from ..approval import NotApproved
from ..config import McpServer, Secrets
from ..problem import ToolProblem
from ..servers.base import NEEDED, OUTSIDE, SLIP, VIEW, kit
from ..servers.catalog import BUILDERS
from .approvals import declined
from .toolbox import Picture, Result, Tool

if TYPE_CHECKING:
    from .app import Hub

log = logging.getLogger(__name__)
# Tools that could act on a stranger's behalf even though they need no slip.
GUARDED = {"send_to_my_phone", "add_event", "move_event"}
OPEN_TO_GUESTS = {"weather", "media"}


class _Bearer(httpx.Auth):
    def __init__(self, token: str) -> None:
        self._token = token

    def auth_flow(self, request: httpx.Request) -> Any:
        if self._token:
            request.headers["Authorization"] = f"Bearer {self._token}"
        yield request


class Gateway:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.state: dict[str, str] = {}
        self.clients: dict[str, Any] = {}
        self._tasks: list[asyncio.Task[None]] = []
        self._closing = False
        self._ready: list[asyncio.Event] = []

    async def start(self) -> None:
        cfg = self.hub.cfg
        for name in BUILDERS:
            setting = getattr(cfg.servers, name, None)
            if name == "tutor" or setting is None:
                continue  # the hub runs study sessions itself
            if name != "messages" and not setting.enabled:
                continue
            if setting.url:
                key = Secrets("servers").get(f"{name.upper()}_KEY")
                self._keep(name, partial(Client, setting.url, auth=_Bearer(key)), None)
            else:
                made = BUILDERS[name](kit(cfg, name, self.hub.robot_key, self.hub.http, self.hub.folder / "servers",
                                          self.hub.secrets.get(name)))
                self._keep(name, partial(Client, made), None)
        for name, other in cfg.mcp.items():
            token = Secrets("mcp").get(other.token)
            self._keep(name, partial(Client, other.url, auth=_Bearer(token), read_timeout_seconds=60), other)
        # Servers inside the hub answer at once. Far ones may take their time; the hub starts without them.
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(asyncio.gather(*(e.wait() for e in self._ready)), 3)

    async def stop(self) -> None:
        self._closing = True
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    def _keep(self, name: str, connect: Callable[[], Any], other: McpServer | None) -> None:
        self.state[name] = "connecting"
        ready = asyncio.Event()
        self._ready.append(ready)
        self._tasks.append(asyncio.get_running_loop().create_task(self._stay(name, connect, other, ready)))

    async def _stay(self, name: str, connect: Callable[[], Any], other: McpServer | None, ready: asyncio.Event) -> None:
        """Stay connected. A connection must be opened and closed in one task, so this one owns it."""
        wait = 5.0
        while True:
            try:
                async with connect() as client:
                    for tool in (await client.list_tools()).tools:
                        self._add(name, tool, other)
                    self.clients[name] = client
                    self.state[name], wait = "connected", 5.0
                    ready.set()
                    while True:
                        await asyncio.sleep(60)
                        await client.list_tools(cache_mode="refresh")
            except asyncio.CancelledError:
                raise
            except BaseException as exc:
                log.warning("server %s: %s", name, type(exc).__name__)
                self.state[name] = "not reachable"
                self.clients.pop(name, None)
                if self._closing:
                    return  # the "stop" came wrapped in another error
                await asyncio.sleep(wait)
                wait = min(300.0, wait * 2)

    def _add(self, server: str, tool: Any, other: McpServer | None) -> None:
        name = tool.name if other is None else re.sub(r"[^A-Za-z0-9_-]", "_", f"{server}_{tool.name}")[:64]
        if self.hub.toolbox.get(name):
            return  # reconnected: the tool is there and finds the new connection by itself
        words = (tool.description or tool.name)[:1500]

        async def call(args: dict[str, Any]) -> Result:
            return await self.call(server, tool.name, args, other)

        self.hub.toolbox.add(Tool(name, words if other is None else f"[{server}] {words}",
                                  tool.input_schema or {"type": "object", "properties": {}}, call,
                                  private=server not in OPEN_TO_GUESTS, guarded=tool.name in GUARDED))

    async def call(self, server: str, tool: str, args: dict[str, Any], other: McpServer | None = None) -> Result:
        client = self.clients.get(server)
        if client is None:
            raise ToolProblem(f"The {server} server can't be reached right now.")
        if other is not None and tool not in other.allow:
            payload = {"server": server, "tool": tool, "args": args}
            verdict = await self.hub.ask("hub", "tool.use", payload)
            if verdict.answer != "yes":
                return Result(declined(verdict, tool))
            try:
                self.hub.checker.check(verdict.token, "tool.use", payload)
            except NotApproved as exc:
                raise ToolProblem(f"Not done: {exc}.") from exc
        reply = await self._ask(client, server, tool, args, None)
        meta = (reply.meta or {}) if other is None else {}
        need = meta.get(NEEDED)
        if need:
            if need["audience"] != server:
                raise ToolProblem("The server asked for approval in another server's name.")
            verdict = await self.hub.ask(need["audience"], need["scope"], need["payload"])
            if verdict.answer != "yes":
                return Result(declined(verdict, "It"))
            reply = await self._ask(client, server, tool, args, {SLIP: verdict.token})
            meta = reply.meta or {}
        words, pictures = [], []
        for block in reply.content:
            if block.type == "text":
                words.append(block.text)
            elif block.type == "image":
                pictures.append(Picture(base64.b64decode(block.data), block.mime_type))
        view = meta.get(VIEW)
        if view and not reply.is_error:
            self.hub.show_from_tool(view["kind"], view["data"])
        outside = str(meta.get(OUTSIDE, "")) if other is None else f"the {server} server"
        return Result("\n".join(words) or "Done.", pictures, bool(reply.is_error), outside)

    async def read(self, server: str, tool: str, args: dict[str, Any]) -> list[dict[str, Any]] | None:
        """For the hub's own use: no card, no model. None when the server can't be reached."""
        client = self.clients.get(server)
        if client is None:
            return None
        try:
            reply = await self._ask(client, server, tool, args, None)
            if reply.is_error:
                return None
            data = json.loads(reply.content[0].text)
        except ToolProblem:
            return None
        except ValueError:
            return []  # "Nothing matches." is not JSON
        return data if isinstance(data, list) else []

    @staticmethod
    async def _ask(client: Any, server: str, tool: str, args: dict[str, Any], meta: dict[str, Any] | None) -> Any:
        try:
            return await client.call_tool(tool, args, meta=meta)
        except Exception as exc:
            raise ToolProblem(f"The {server} server didn't answer ({type(exc).__name__}).") from exc
