"""From words to sound: one voice for English, one for French, played in order and interruptible."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from ..config import Audio, Speech
from ..speech_text import Phrase
from . import models

log = logging.getLogger(__name__)
FRAME_SECONDS = 0.05


class Synth(Protocol):
    def make(self, phrase: Phrase) -> tuple[np.ndarray, int]: ...


class Voices:
    """Supertonic 3, running in the house. One speaker, many languages."""

    def __init__(self, folder: Path, cfg: Speech) -> None:
        import sherpa_onnx

        self._cfg = cfg
        self._sherpa = sherpa_onnx
        model = folder / models.VOICES
        config = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                supertonic=sherpa_onnx.OfflineTtsSupertonicModelConfig(
                    duration_predictor=str(model / "duration_predictor.int8.onnx"),
                    text_encoder=str(model / "text_encoder.int8.onnx"),
                    vector_estimator=str(model / "vector_estimator.int8.onnx"),
                    vocoder=str(model / "vocoder.int8.onnx"),
                    tts_json=str(model / "tts.json"),
                    unicode_indexer=str(model / "unicode_indexer.bin"),
                    voice_style=str(model / "voice.bin"),
                ),
                num_threads=cfg.threads,
            ))
        if not config.validate():
            raise RuntimeError(f"the voice in {model} could not be loaded")
        self._tts = sherpa_onnx.OfflineTts(config)

    def make(self, phrase: Phrase) -> tuple[np.ndarray, int]:
        how = self._sherpa.GenerationConfig()
        how.sid = self._cfg.speaker
        how.num_steps = self._cfg.quality_steps
        how.speed = self._cfg.french_speed if phrase.lang == "fr" else self._cfg.speed
        how.extra["lang"] = phrase.lang
        audio = self._tts.generate(phrase.text, how)
        return np.asarray(audio.samples, dtype=np.float32), int(audio.sample_rate)


class Player(Protocol):
    def play(self, samples: np.ndarray, rate: int, stop: threading.Event,
             level: Callable[[float], None], volume: Callable[[], float]) -> None: ...


class SoundCard:
    """Plays through the system's sound, a twentieth of a second at a time so it can stop at once."""

    def __init__(self, cfg: Audio) -> None:
        self._device = cfg.output_device or None
        self._loudest = cfg.loudest
        self._stream: Any = None
        self._rate = 0

    def play(self, samples: np.ndarray, rate: int, stop: threading.Event,
             level: Callable[[float], None], volume: Callable[[], float]) -> None:
        import sounddevice as sd

        if self._stream is None or self._rate != rate:
            self.close()
            self._stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", device=self._device,
                                           latency="low")
            self._stream.start()
            self._rate = rate
        frame = int(rate * FRAME_SECONDS)
        for at in range(0, len(samples), frame):
            if stop.is_set():
                self._stream.abort()
                self._stream.start()
                return
            piece = samples[at:at + frame] * volume() * self._loudest
            level(loudness(samples[at:at + frame]))
            self._stream.write(np.ascontiguousarray(piece.reshape(-1, 1), dtype=np.float32))

    def close(self) -> None:
        if self._stream is not None:
            self._stream.close()
            self._stream = None


def loudness(samples: np.ndarray) -> float:
    """0 to 1, for moving the mouth."""
    if not len(samples):
        return 0.0
    return float(min(1.0, np.sqrt(np.mean(np.square(samples))) * 6))


class Mouth:
    """Two threads: one makes the next phrase while the other says the current one, so there are no gaps."""

    def __init__(self, synth: Synth, player: Player, volume: float,
                 on_talking: Callable[[bool], None], on_level: Callable[[float], None]) -> None:
        self._synth, self._player = synth, player
        self._on_talking, self._on_level = on_talking, on_level
        self.volume = volume
        self._phrases: queue.Queue[tuple[int, Phrase | tuple[np.ndarray, int]] | None] = queue.Queue()
        self._sounds: queue.Queue[tuple[int, np.ndarray, int] | None] = queue.Queue(maxsize=4)
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._round = 0
        self._waiting = 0
        self.quiet = threading.Event()
        self.quiet.set()
        self._threads = [threading.Thread(target=t, daemon=True, name=n)
                         for t, n in ((self._make, "voice-make"), (self._say, "voice-say"))]
        for thread in self._threads:
            thread.start()

    def play(self, samples: np.ndarray, rate: int) -> None:
        """A sound instead of words, in its turn."""
        self.say((samples, rate))

    def say(self, phrase: Phrase | tuple[np.ndarray, int]) -> None:
        with self._lock:
            self._waiting += 1
            if self.quiet.is_set():
                self.quiet.clear()
                self._on_talking(True)
            self._phrases.put((self._round, phrase))

    def hush(self) -> None:
        """Stop now and forget everything not yet said."""
        with self._lock:
            self._round += 1
            self._stop.set()

    def _finished_one(self) -> None:
        with self._lock:
            self._waiting -= 1
            if self._waiting == 0:
                self._on_level(0.0)
                self.quiet.set()
                self._on_talking(False)

    def _make(self) -> None:
        while (item := self._phrases.get()) is not None:
            round_, phrase = item
            sound, rate = np.zeros(0, dtype=np.float32), 0
            if round_ == self._round:
                try:
                    sound, rate = self._synth.make(phrase) if isinstance(phrase, Phrase) else phrase
                except Exception:
                    log.exception("could not say %r", phrase)
            self._sounds.put((round_, sound, rate))
        self._sounds.put(None)

    def _say(self) -> None:
        while (item := self._sounds.get()) is not None:
            round_, sound, rate = item
            with self._lock:
                current = round_ == self._round
                if current:
                    self._stop.clear()
            if current and len(sound):
                try:
                    self._player.play(sound, rate, self._stop, self._on_level, lambda: self.volume)
                except Exception:
                    log.exception("could not play sound")
            self._finished_one()

    def close(self) -> None:
        self.hush()
        self._phrases.put(None)
