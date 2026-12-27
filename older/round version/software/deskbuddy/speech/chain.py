"""Try the fast speech server first, and the robot's own models when it doesn't answer.

A server that failed is left alone for a while, so one that is switched off costs a second once and not every time.
"""

from __future__ import annotations

import logging
import ssl
import time
from collections.abc import Callable, Sequence
from typing import Any

import httpx2 as httpx
import numpy as np

from ..config import Speech
from ..speech_text import Phrase
from .listen import as_wav, from_wav

log = logging.getLogger(__name__)
LEAVE_ALONE = 20.0


class Chain:
    """Calls each way in turn until one works."""

    def __init__(self, ways: Sequence[tuple[str, Callable[..., Any]]]) -> None:
        self._ways = list(ways)
        self._not_before: dict[str, float] = {}
        self.used = ""

    def __call__(self, *args: Any) -> Any:
        problem: Exception = RuntimeError("no speech engine is set up")
        last = self._ways[-1][0] if self._ways else ""
        for name, way in self._ways:
            if name != last and time.monotonic() < self._not_before.get(name, 0):
                continue
            try:
                result = way(*args)
            except Exception as exc:
                log.warning("speech by %s failed: %s", name, type(exc).__name__)
                self._not_before[name], problem = time.monotonic() + LEAVE_ALONE, exc
                continue
            self.used = name
            return result
        raise problem


class SpeechServer:
    """Any server with OpenAI's /v1/audio endpoints: the hub, or another one in the homelab."""

    def __init__(self, base: str, key: str, cfg: Speech, trust: ssl.SSLContext | bool = True) -> None:
        self._cfg = cfg
        self._http = httpx.Client(base_url=base.rstrip("/") + "/", verify=trust,
                                  headers={"Authorization": f"Bearer {key}"} if key else {},
                                  timeout=httpx.Timeout(12, connect=1.0))

    def hear(self, samples: np.ndarray, lang: str = "") -> str:
        fields = {"model": self._cfg.server_hears_with, **({"language": lang} if lang else {})}
        reply = self._http.post("audio/transcriptions", data=fields,
                                files={"file": ("speech.wav", as_wav(samples), "audio/wav")})
        reply.raise_for_status()
        return str(reply.json()["text"]).strip()

    def make(self, phrase: Phrase) -> tuple[np.ndarray, int]:
        french = phrase.lang == "fr"
        reply = self._http.post("audio/speech", json={
            "model": self._cfg.server_speaks_with, "input": phrase.text, "response_format": "wav",
            "voice": self._cfg.server_french_voice if french else self._cfg.server_voice,
            "speed": self._cfg.french_speed if french else self._cfg.speed})
        reply.raise_for_status()
        return from_wav(reply.content)
