"""What the model may do with the robot's own body and screen."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Annotated

from pydantic import Field

from .toolbox import Result

if TYPE_CHECKING:
    from .app import Hub


def register(hub: Hub) -> None:
    tool = hub.toolbox.tool

    @tool()
    def show_text(title: Annotated[str, Field(max_length=80)], text: Annotated[str, Field(max_length=8000, description=(
            "Markdown. Put formulas in LaTeX between $ signs, or $$ for a line of its own"))]) -> str:
        """Put steps, formulas, code, a table or a longer text on the round screen. Short lines read best."""
        if hub.drill.now:
            return "A study session is on the screen, so nothing was shown."
        hub.show("text", title=title, text=text)
        return "It is on the screen."

    @tool()
    async def look(why: Annotated[str, Field(max_length=60, description="Shown on the screen, like: your worksheet")]
                   ) -> Result:
        """Take one photo with the camera, when they ask you to look at something or hold it up. The screen shows what
        the camera sees and counts down first."""
        picture = await hub.photo(why)
        return Result("Here is the photo.", [picture], outside="the photo, if there is writing in it")

    @tool()
    def guest_mode() -> str:
        """Hide everything personal because a visitor is here. Only a finger on the screen turns it off again."""
        hub.spawn(_later(hub))
        return "Guest mode is on from the next sentence."

    @tool()
    def fresh_start() -> str:
        """Forget this conversation and begin a new one, when they ask for that."""
        hub.brain.forget_after_turn = True
        return "The next thing they say starts a new conversation."


async def _later(hub: Hub) -> None:
    """Changing who may see what starts a new conversation, so it waits for this turn to end."""
    while hub.turn_running():
        await asyncio.sleep(0.1)
    hub.set_guest(True)
