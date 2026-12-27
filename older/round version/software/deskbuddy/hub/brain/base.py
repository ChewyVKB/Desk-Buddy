"""What every language model provider looks like to the rest of the hub."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..toolbox import Picture, Result, Tool

Emit = Callable[[str], None]
RunTool = Callable[[str, Any], Awaitable[Result]]


class BrainError(Exception):
    """A reason this provider can't answer, in words fit to say out loud."""

    def __init__(self, spoken: str, *, try_another: bool = True) -> None:
        super().__init__(spoken)
        self.spoken = spoken
        self.try_another = try_another


@dataclass
class Turn:
    text: str
    note: str = ""
    pictures: list[Picture] = field(default_factory=list)
    pdfs: list[bytes] = field(default_factory=list)
    effort: str = "chat"
    # Filled in by the provider: (title, address) of each web page the answer relied on.
    sources: list[tuple[str, str]] = field(default_factory=list)
    # Called when a stranger's words arrive some other way than through a tool of ours: "web pages".
    read_outside: Callable[[str], None] = lambda _: None


@dataclass
class Setup:
    """What a conversation starts with. It never changes during the conversation."""

    system: str
    tools: list[Tool]


class Conversation(Protocol):
    async def reply(self, turn: Turn, emit: Emit, run_tool: RunTool) -> str: ...
