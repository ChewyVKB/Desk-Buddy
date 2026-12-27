"""What Claude Code, Codex and other agents may do with the robot, over the Model Context Protocol.

They can speak to you, show you something and ask you a question. They can't read your mail or your calendar, and an
answer to their question is only words: it never counts as an approval for anything else.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Annotated

from mcp.server import MCPServer
from pydantic import Field

from ..store import iso, now_utc
from ..tutor import NewCard

if TYPE_CHECKING:
    from .app import Hub


def agent_door(hub: Hub) -> MCPServer:
    server = MCPServer("desk-buddy", version="1.0.0", log_level="WARNING", instructions=(
        "Desk Buddy is a small robot on the desk of the person you work for. Use it to tell them something worth "
        "hearing aloud, such as a finished job, or to ask for a decision when they may be away from the keyboard. Keep "
        "spoken text to one or two sentences."))

    @server.tool()
    async def say(text: Annotated[str, Field(max_length=400)]) -> str:
        """Say something out loud. It waits for a good moment, and stays silent during quiet hours."""
        await hub.announce(text, title="From an agent", push=not hub.someone_here())
        return "It is quiet time, so it is only on the screen." if hub.quiet_now() else "The robot is saying it."

    @server.tool()
    async def show(title: Annotated[str, Field(max_length=80)], text: Annotated[str, Field(max_length=8000)]) -> str:
        """Put a page of Markdown on the robot's screen."""
        if hub.busy():
            return "They are in the middle of something, so nothing was shown."
        hub.show("text", title=title, text=text)
        return "It is on the screen."

    @server.tool()
    async def ask(question: Annotated[str, Field(max_length=300)],
                  details: Annotated[str, Field(max_length=3000)] = "") -> str:
        """Ask a question and wait up to two minutes. The answer is yes, no, or whatever they said instead. No answer
        counts as no."""
        if hub.busy():
            return "They are busy right now. Try again in a few minutes."
        if not hub.someone_here():
            await hub.push(question, "Your robot has a question")
        return await hub.question(question, details)

    @server.tool()
    async def remind(text: Annotated[str, Field(max_length=200)],
                     in_minutes: Annotated[float, Field(gt=0, le=60 * 24 * 30)]) -> str:
        """Set a spoken reminder."""
        hub.planner.add("reminder", text, iso(now_utc() + timedelta(minutes=in_minutes)))
        return "Set."

    @server.tool()
    async def add_flashcards(deck: Annotated[str, Field(min_length=1, max_length=80)],
                             cards: Annotated[list[NewCard], Field(min_length=1, max_length=100)]) -> str:
        """Add flashcards for them to study. One fact per card."""
        return f"Added {hub.tutor.add(deck, cards)} cards."

    @server.tool()
    async def status() -> dict[str, bool]:
        """Is somebody there, and is it a good moment?"""
        return {"someone_is_there": hub.someone_here(), "busy": hub.busy(), "quiet_hours": hub.quiet_now(),
                "asleep": hub.asleep}

    return server
