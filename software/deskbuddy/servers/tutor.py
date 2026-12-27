"""The French tutor and flashcards, for any MCP client. The robot's own hub uses the same engine directly."""

from __future__ import annotations

from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.types import CallToolResult
from pydantic import Field

from ..store import Store
from ..tutor import Lang, NewCard, Tutor, compare
from .base import CHANGES, READS, Kit, answer, new_server, plain_errors


def build(kit: Kit, tutor: Tutor | None = None) -> MCPServer:
    server = new_server("tutor", "Flashcards on a spaced-repetition schedule (FSRS), and French speaking practice.")
    me = tutor or Tutor(Store(kit.folder / "tutor.db"), kit.now, kit.cfg.study.new_cards_per_day)

    @server.tool(annotations=READS, structured_output=False)
    @plain_errors
    async def study_overview() -> CallToolResult:
        """The decks, how many cards are due, and today's numbers."""
        return answer({"decks": me.decks(), **me.stats()})

    @server.tool(annotations=READS, structured_output=False)
    @plain_errors
    async def next_cards(deck: str = "", limit: Annotated[int, Field(ge=1, le=100)] = 10) -> CallToolResult:
        """The cards to study now, due ones first. Each has an id for grade_card."""
        return answer([{k: c[k] for k in ("id", "deck", "front", "back", "note", "front_lang", "back_lang")}
                       for c in me.pick(me.deck(deck) if deck else "", limit)] or "Nothing is due.")

    @server.tool(annotations=CHANGES, structured_output=False)
    @plain_errors
    async def grade_card(id: str, rating: Literal["again", "hard", "good", "easy"]) -> CallToolResult:
        """Record how well a card was known. This moves it on its schedule."""
        due = me.grade(id, rating)
        return answer({"due": due.astimezone(kit.cfg.tz).strftime("%Y-%m-%d %H:%M")})

    @server.tool(annotations=CHANGES, structured_output=False)
    @plain_errors
    async def add_cards(deck: Annotated[str, Field(min_length=1, max_length=80)],
                        cards: Annotated[list[NewCard], Field(min_length=1, max_length=100)],
                        front_language: Lang = "en", back_language: Lang = "en") -> CallToolResult:
        """Add flashcards, one fact per card. Cards that are already there are skipped."""
        return answer({"added": me.add(deck, cards, front_language, back_language)})

    @server.tool(annotations=READS, structured_output=False)
    @plain_errors
    async def check_speaking(target: Annotated[str, Field(min_length=1, max_length=300)],
                             heard: Annotated[str, Field(max_length=600)]) -> CallToolResult:
        """Compare a French sentence with what speech recognition heard. Says which words came through. It can't
        judge an accent."""
        said = compare(target, heard)
        return answer({"score": said.score, "words": said.words, "hints": said.hints})

    return server
