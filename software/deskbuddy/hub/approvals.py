"""Asking the person, through the robot, and waiting for a slip."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from ..protocol import Confirm, ConfirmGone, Message, Verdict
from ..store import new_id

WAIT_SECONDS = 120


class Approvals:
    def __init__(self, send: Callable[[Message], None]) -> None:
        self._send = send
        self._one_at_a_time = asyncio.Lock()
        self._answer: asyncio.Future[Verdict] | None = None
        self.pending: Confirm | None = None

    async def ask(self, audience: str, scope: str, payload: dict[str, Any], careful: list[str] | None = None) -> Verdict:
        """Silence, a lost connection and anything unclear all mean no."""
        async with self._one_at_a_time:
            request = Confirm(id=new_id(), audience=audience, scope=scope, payload=payload, careful=careful or [],
                              seconds=WAIT_SECONDS)
            self.pending, self._answer = request, asyncio.get_running_loop().create_future()
            self._send(request)
            try:
                return await asyncio.wait_for(self._answer, WAIT_SECONDS)
            except TimeoutError:
                return Verdict(id=request.id, answer="no")
            finally:
                self.pending = self._answer = None
                self._send(ConfirmGone(id=request.id))

    def hear(self, verdict: Verdict) -> bool:
        """An answer must name the question it answers, so a late tap can't approve something newer."""
        if self.pending is None or self._answer is None or self._answer.done() or verdict.id != self.pending.id:
            return False
        if verdict.answer == "yes" and not verdict.token:
            verdict = Verdict(id=verdict.id, answer="no")
        self._answer.set_result(verdict)
        return True

    def cancel(self) -> None:
        if self.pending and self._answer and not self._answer.done():
            self._answer.set_result(Verdict(id=self.pending.id, answer="no"))


def declined(verdict: Verdict, what: str) -> str:
    if verdict.answer == "change":
        return (f"{what} was NOT done. Instead of yes, the reply was: {verdict.words!r}. Change it to match and call "
                "the tool again, or drop it.")
    return f"{what} was NOT done: the answer was no."
