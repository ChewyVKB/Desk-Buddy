"""Local models (Ollama, LM Studio, llama.cpp, vLLM) and OpenAI, over the chat completions API."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import openai

from ...config import OpenAICompatible
from ..toolbox import fence
from .base import BrainError, Emit, RunTool, Setup, Turn

log = logging.getLogger(__name__)
MAX_STEPS = 12


class ThinkingFilter:
    """Many local models think out loud between <think> tags. Nobody wants to hear that."""

    def __init__(self, emit: Emit) -> None:
        self._emit = emit
        self._buffer = ""
        self._thinking = False

    def feed(self, text: str) -> None:
        self._buffer += text
        while True:
            tag = "</think>" if self._thinking else "<think>"
            at = self._buffer.find(tag)
            if at >= 0:
                if not self._thinking and at:
                    self._emit(self._buffer[:at])
                self._buffer = self._buffer[at + len(tag):]
                self._thinking = not self._thinking
                continue
            keep = next((n for n in range(min(len(tag) - 1, len(self._buffer)), 0, -1)
                         if self._buffer.endswith(tag[:n])), 0)
            ready, self._buffer = self._buffer[:len(self._buffer) - keep], self._buffer[len(self._buffer) - keep:]
            if ready and not self._thinking:
                self._emit(ready)
            return

    def close(self) -> None:
        if self._buffer and not self._thinking:
            self._emit(self._buffer)
        self._buffer = ""


class OpenAIConversation:
    def __init__(self, name: str, cfg: OpenAICompatible, setup: Setup, key: str = "",
                 client: openai.AsyncOpenAI | None = None) -> None:
        self._name = name
        self._cfg = cfg
        self._client = client or openai.AsyncOpenAI(base_url=cfg.base_url, api_key=key or "not-needed", timeout=180)
        self._messages: list[dict[str, Any]] = [{"role": "system", "content": setup.system}]
        self._tools = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.schema}}
            for t in setup.tools
        ] if cfg.tools else []

    async def reply(self, turn: Turn, emit: Emit, run_tool: RunTool) -> str:
        mark = len(self._messages)
        self._messages.append({"role": "user", "content": self._user_content(turn)})
        try:
            return await self._loop(emit, run_tool)
        except openai.APIConnectionError as exc:
            del self._messages[mark:]
            raise BrainError(f"I can't reach the {self._name} model. Is that machine on?") from exc
        except openai.APIError as exc:
            del self._messages[mark:]
            log.warning("%s request failed: %s", self._name, exc)
            raise BrainError(f"The {self._name} model returned an error. It's in my log.") from exc
        except BaseException:
            del self._messages[mark:]
            raise

    def _user_content(self, turn: Turn) -> Any:
        text = f"{turn.note}\n{turn.text}" if turn.note else turn.text
        if turn.pdfs:
            text += "\n(A PDF was attached, but this model can't read PDFs. Say so.)"
        if not turn.pictures:
            return text
        if not self._cfg.vision:
            return text + "\n(A photo was attached, but this model can't see. Say so.)"
        return [{"type": "text", "text": text}, *map(self._image, turn.pictures)]

    @staticmethod
    def _image(p: Any) -> dict[str, Any]:
        return {"type": "image_url", "image_url": {"url": f"data:{p.media_type};base64,{p.b64}"}}

    async def _loop(self, emit: Emit, run_tool: RunTool) -> str:
        said: list[str] = []

        def heard(text: str) -> None:
            said.append(text)
            emit(text)

        for _ in range(MAX_STEPS):
            request: dict[str, Any] = {"model": self._cfg.model, "messages": self._messages, "stream": True}
            if self._tools:
                request["tools"] = self._tools
            raw: list[str] = []
            calls: dict[int, dict[str, str]] = {}
            quiet = ThinkingFilter(heard)
            async for chunk in await self._client.chat.completions.create(**request):
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    raw.append(delta.content)
                    quiet.feed(delta.content)
                for part in delta.tool_calls or []:
                    call = calls.setdefault(part.index, {"id": "", "name": "", "args": ""})
                    call["id"] = part.id or call["id"]
                    if part.function:
                        call["name"] += part.function.name or ""
                        call["args"] += part.function.arguments or ""
            quiet.close()
            spoken = re.sub(r"<think>.*?</think>", "", "".join(raw), flags=re.S).strip()
            message: dict[str, Any] = {"role": "assistant", "content": spoken}
            ordered = [calls[i] for i in sorted(calls)]
            for n, call in enumerate(ordered):
                call["id"] = call["id"] or f"call_{len(self._messages)}_{n}"
            if ordered:
                message["tool_calls"] = [
                    {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["args"] or "{}"}}
                    for c in ordered
                ]
            self._messages.append(message)
            if not ordered:
                return "".join(said)
            pictures = []
            for call in ordered:
                try:
                    args = json.loads(call["args"] or "{}")
                except ValueError:
                    args = None
                outcome = await run_tool(call["name"], args)
                pictures += outcome.pictures
                self._messages.append({"role": "tool", "tool_call_id": call["id"], "content": fence(outcome)})
            if pictures:
                self._messages.append({
                    "role": "user",
                    "content": [{"type": "text", "text": "Here is the photo from that tool."},
                                *map(self._image, pictures)] if self._cfg.vision
                    else "The tool took a photo, but this model can't see it. Say so.",
                })
            heard(" ")
        raise BrainError("That took more steps than I expected, so I stopped.", try_another=False)
