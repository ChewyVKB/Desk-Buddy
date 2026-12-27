"""Claude, through Anthropic's own SDK, with a hand-written tool loop.

The loop is written out here instead of using the SDK's tool runner because some tools stop and wait
for a person to say yes, and because an interrupted turn has to be undone cleanly.
"""

from __future__ import annotations

import base64
import logging
from collections.abc import Callable
from typing import Any

import anthropic

from ...config import ClaudeCfg
from ..toolbox import fence
from .base import BrainError, Emit, RunTool, Setup, Turn

log = logging.getLogger(__name__)

MAX_TOKENS = 16_000
MAX_STEPS = 16
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# US dollars per million tokens: input, output, cache read. Cache writes cost 1.25x input.
# From Anthropic's price list, December 2026. Only used for the running estimate and the daily limit.
PRICES = {
    "claude-fable-5-2": (8.0, 40.0, 0.20),
    "claude-opus-5-6": (4.0, 20.0, 0.20),
    "claude-sonnet-5-6": (2.0, 10.0, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
WEB_SEARCH_USD = 0.01


def cost_of(model: str, usage: Any) -> float:
    price_in, price_out, price_read = PRICES.get(model, PRICES["claude-opus-5-6"])
    searches = getattr(getattr(usage, "server_tool_use", None), "web_search_requests", 0) or 0
    return (
        (usage.input_tokens or 0) * price_in
        + (usage.cache_creation_input_tokens or 0) * price_in * 1.25
        + (usage.cache_read_input_tokens or 0) * price_read
        + (usage.output_tokens or 0) * price_out
    ) / 1_000_000 + searches * WEB_SEARCH_USD


class ClaudeConversation:
    """One conversation. Its history only ever grows, which the newest models require."""

    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        cfg: ClaudeCfg,
        setup: Setup,
        on_cost: Callable[[float], None],
    ) -> None:
        self._client = client
        self._cfg = cfg
        self._on_cost = on_cost
        self._messages: list[Any] = []
        self._container: str | None = None
        self._system = [{"type": "text", "text": setup.system, "cache_control": {"type": "ephemeral"}}]
        # Tool input streams as it is written, so long ones don't stall. That makes checking it our job: a tool runs
        # only after the model has stopped for it, and the toolbox checks every argument first.
        self._tools: list[dict[str, Any]] = [
            {"name": t.name, "description": t.description, "input_schema": t.schema, "eager_input_streaming": True}
            for t in setup.tools
        ]
        if cfg.web_search:
            self._tools.append({"type": "web_search_20260318", "name": "web_search", "max_uses": 5})

    async def reply(self, turn: Turn, emit: Emit, run_tool: RunTool) -> str:
        mark = len(self._messages)
        self._messages.append({"role": "user", "content": self._user_content(turn)})
        try:
            return await self._loop(turn, emit, run_tool, mark)
        except BaseException:
            # Interrupted or failed: forget this whole turn, so the history stays valid.
            del self._messages[mark:]
            raise

    @staticmethod
    def _user_content(turn: Turn) -> list[dict[str, Any]]:
        content: list[dict[str, Any]] = [
            {"type": "image", "source": {"type": "base64", "media_type": p.media_type, "data": p.b64}}
            for p in turn.pictures
        ]
        content += [
            {"type": "document",
             "source": {"type": "base64", "media_type": "application/pdf",
                        "data": base64.standard_b64encode(pdf).decode("ascii")}}
            for pdf in turn.pdfs
        ]
        content.append({"type": "text", "text": f"{turn.note}\n{turn.text}" if turn.note else turn.text})
        return content

    def _request(self, turn: Turn) -> dict[str, Any]:
        effort = {"chat": self._cfg.chat_effort, "study": self._cfg.study_effort,
                  "deep": self._cfg.deep_effort}[turn.effort]
        request: dict[str, Any] = {
            "model": self._cfg.model,
            "max_tokens": MAX_TOKENS,
            "system": self._system,
            "messages": self._messages,
            "tools": self._tools,
            "output_config": {"effort": effort},
            "cache_control": {"type": "ephemeral"},
        }
        if self._container:
            request["container"] = self._container
        if not self._cfg.model.startswith("claude-haiku"):
            # If a safety check declines a harmless question, another Claude model gets to try.
            request["betas"] = [FALLBACK_BETA]
            request["fallbacks"] = "default"
        return request

    async def _loop(self, turn: Turn, emit: Emit, run_tool: RunTool, mark: int) -> str:
        said: list[str] = []
        bad_json = 0
        steps = 0
        while steps < MAX_STEPS:
            steps += 1
            try:
                async with self._client.beta.messages.stream(**self._request(turn)) as stream:
                    async for event in stream:
                        if event.type == "text":
                            said.append(event.text)
                            emit(event.text)
                    response = await stream.get_final_message()
                bad_json = 0
            except ValueError:
                # The tool arguments weren't valid JSON. Nothing was run, so just ask again.
                bad_json += 1
                if bad_json > 2:
                    raise BrainError("I got myself in a tangle there. Could you ask me again?") from None
                continue
            except TypeError as exc:
                if "authentication" not in str(exc):
                    raise
                raise BrainError("I have no Claude key yet. It goes in secrets, brain dot env, on the hub.") from exc
            except anthropic.APIError as exc:
                raise _explain(exc) from exc
            except anthropic.AnthropicError as exc:
                log.warning("Claude sign-in: %s", exc)
                raise BrainError("I have no Claude key yet. It goes in secrets, brain dot env, on the hub.") from exc

            self._on_cost(cost_of(self._cfg.model, response.usage))
            if response.container:
                self._container = response.container.id
            for block in response.content:
                if block.type == "web_search_tool_result":
                    turn.read_outside("web pages")
                for cite in getattr(block, "citations", None) or []:
                    link = (getattr(cite, "title", "") or "", getattr(cite, "url", "") or "")
                    if link[1] and link not in turn.sources:
                        turn.sources.append(link)
            stop = response.stop_reason

            if stop == "refusal":
                del self._messages[mark:]
                sorry = "That's one I can't help with."
                emit(sorry)
                return "".join(said) + sorry
            if stop == "schema_enforcement_failed":
                continue

            self._messages.append({"role": "assistant", "content": response.content})
            if stop == "pause_turn":
                continue
            calls = [b for b in response.content if b.type == "tool_use"]
            if stop != "tool_use" or not calls:
                if stop in ("max_tokens", "model_context_window_exceeded"):
                    if calls:
                        # A cut-off call has no answer to give it, so this turn can't stay in the history.
                        del self._messages[mark:]
                    tail = " I ran out of room there. Ask me to go on."
                    emit(tail)
                    said.append(tail)
                return "".join(said)

            results = []
            for call in calls:
                outcome = await run_tool(call.name, call.input)
                blocks: list[dict[str, Any]] = [{"type": "text", "text": fence(outcome) or "(nothing)"}]
                blocks += [
                    {"type": "image", "source": {"type": "base64", "media_type": p.media_type, "data": p.b64}}
                    for p in outcome.pictures
                ]
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": blocks,
                                "is_error": outcome.error})
            self._messages.append({"role": "user", "content": results})
            if said and not said[-1].endswith((" ", "\n")):
                said.append(" ")
                emit(" ")
        raise BrainError("That took more steps than I expected, so I stopped.", try_another=False)


def _explain(exc: anthropic.APIError) -> BrainError:
    log.warning("Claude request failed: %s", exc)
    if isinstance(exc, anthropic.AuthenticationError):
        return BrainError("My Claude key isn't being accepted. It needs a look in the settings.")
    if isinstance(exc, anthropic.RateLimitError):
        return BrainError("Claude asked me to slow down. Give me a minute.")
    if isinstance(exc, anthropic.BadRequestError):
        if "credit balance" in str(exc).lower():
            return BrainError("My Claude account is out of credit.")
        return BrainError("Claude didn't accept that request. The details are in my log.")
    if isinstance(exc, anthropic.APIConnectionError):
        return BrainError("I can't reach Claude right now. Is the internet up?")
    return BrainError("Claude is having trouble at the moment. Try again shortly.")
