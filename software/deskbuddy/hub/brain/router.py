"""Chooses which model answers, when a conversation ends, and what to do when one is unreachable."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

import anthropic

from ...config import Config, Secrets
from ...store import Store
from ..toolbox import Result, Toolbox
from .base import BrainError, Conversation, Emit, Setup, Turn
from .claude import ClaudeConversation
from .openai_compatible import OpenAIConversation
from .persona import system_prompt

log = logging.getLogger(__name__)
CARRY_OVER_TURNS = 4
LONGEST_CONVERSATION = 80
NO_MODEL = "I can't reach a language model right now. Flashcards, timers and lists still work."


class Brain:
    def __init__(self, cfg: Config, store: Store, toolbox: Toolbox, facts: Callable[[], list[str]],
                 only_local: bool = False) -> None:
        self._cfg, self._store, self._toolbox, self._facts = cfg, store, toolbox, facts
        self._only_local = only_local
        self._secrets = Secrets("brain")
        self._claude: anthropic.AsyncAnthropic | None = None
        self._talk: Conversation | None = None
        self._key: tuple[Any, ...] = ()
        self._last = 0.0
        self._recent: list[tuple[str, str]] = []
        self._turns = 0
        # Strangers whose words are in this conversation. While there are any, guarded tools need a finger.
        self.outside: list[str] = []
        self.guest = False
        self.forget_after_turn = False
        self.choice = str(store.get("brain", "")) or cfg.brain.default
        self.make: Callable[[str, Setup], Conversation] = self._make

    def available(self) -> list[str]:
        others = [n for n, o in sorted(self._cfg.brain.others.items()) if o.local or not self._only_local]
        return (["claude"] if self._cfg.brain.claude.enabled and not self._only_local else []) + others

    def use(self, name: str) -> None:
        if name not in self.available():
            raise ValueError(name)
        self.choice = name
        self._store.put("brain", name)
        self.new_conversation()

    def new_conversation(self) -> None:
        self._talk, self._recent, self._turns = None, [], 0
        self.outside.clear()

    def today(self) -> str:
        return datetime.now(self._cfg.tz).strftime("%Y-%m-%d")

    def spent_today(self) -> float:
        return self._store.spend(self.today())

    def order(self) -> list[str]:
        """Who to ask, in turn. With no fallbacks named, a model in the house is the spare."""
        here = self.available()
        spares = self._cfg.brain.fallbacks or [n for n in here if n != "claude" and self._cfg.brain.others[n].local]
        return [n for n in dict.fromkeys([self.choice, *spares]) if n in here]

    async def reply(self, turn: Turn, emit: Emit) -> str:
        budget = self._cfg.brain.claude.daily_budget_usd
        turn.read_outside = self._note_outside
        problem = BrainError(NO_MODEL)
        for name in self.order():
            if name == "claude" and self.spent_today() >= budget:
                problem = BrainError(f"I've used today's Claude budget of {budget:g} dollars.")
                continue
            spoke = False

            def watch(text: str) -> None:
                nonlocal spoke
                spoke = spoke or bool(text.strip())
                emit(text)

            try:
                talk = self._conversation(name, turn)
                text = await talk.reply(turn, watch, self._run_tool)
            except BrainError as exc:
                problem = exc
                if spoke or not exc.try_another:
                    raise
                log.warning("%s could not answer (%s)", name, exc.spoken)
                self._talk = None
                continue
            self._last = time.monotonic()
            self._turns += 1
            self._recent = [*self._recent, (turn.text, text)][-CARRY_OVER_TURNS:]
            if self.forget_after_turn:
                self.forget_after_turn = False
                self.new_conversation()
            return text
        raise problem

    async def _run_tool(self, name: str, args: Any) -> Result:
        result = await self._toolbox.run(name, args, self.guest)
        self._note_outside(result.outside)
        return result

    def _note_outside(self, who: str) -> None:
        if who and who not in self.outside:
            self.outside.append(who)

    def _conversation(self, name: str, turn: Turn) -> Conversation:
        """The current conversation, or a new one when it has gone quiet or its setup has changed."""
        # What the model is told about you and may use is fixed when a conversation starts. A new fact is already in
        # the conversation that saved it, so it only needs to be in the next one.
        key = (name, self.guest, self._toolbox.version)
        stale = time.monotonic() - self._last > self._cfg.brain.new_conversation_after_minutes * 60
        if self._talk is not None and key == self._key and not stale and self._turns < LONGEST_CONVERSATION:
            return self._talk
        if self._recent and not stale:
            past = "\n".join(f"They said: {q[:400]}\nYou said: {a[:400]}" for q, a in self._recent)
            turn.note = f"{turn.note}\n<earlier>\n{past}\n</earlier>".strip()
        else:
            self.outside.clear()
        setup = Setup(system_prompt(self._cfg, self._facts(), self.guest), self._toolbox.listed(self.guest))
        self._talk, self._key, self._turns = self.make(name, setup), key, 0
        return self._talk

    def _make(self, name: str, setup: Setup) -> Conversation:
        if name == "claude":
            if self._claude is None:
                try:
                    # With no key in the file, the SDK looks for a sign-in made with `ant auth login`.
                    self._claude = anthropic.AsyncAnthropic(api_key=self._secrets.get("ANTHROPIC_API_KEY") or None,
                                                            max_retries=2, timeout=300)
                except anthropic.AnthropicError as exc:
                    raise BrainError("I have no Claude key yet. It goes in secrets, brain dot env, on the hub.") from exc
            return ClaudeConversation(self._claude, self._cfg.brain.claude, setup,
                                      lambda usd: self._store.add_spend(self.today(), usd))
        other = self._cfg.brain.others[name]
        return OpenAIConversation(name, other, setup, self._secrets.get(other.api_key))
