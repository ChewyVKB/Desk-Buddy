"""From sound to words: the wake phrase, where speech starts and stops, and transcription.

These classes know nothing about microphones, so they can be tested with recordings.
"""

from __future__ import annotations

import io
import logging
import re
import tempfile
import unicodedata
import wave
from collections import deque
from collections.abc import Callable
from pathlib import Path

import numpy as np

from ..config import Speech
from ..speech_text import Phrase
from . import models

log = logging.getLogger(__name__)
RATE = 16_000


def _one(folder: Path, pattern: str) -> str:
    found = sorted(folder.glob(pattern))
    if not found:
        raise FileNotFoundError(f"{pattern} is missing from {folder}")
    return str(found[0])


GREETINGS = {"hey", "hei", "hay", "hé", "hi", "ay", "ey", "ok", "okay"}


class WakeWord:
    """Listens for the wake phrases. They are plain text, so changing them needs no training."""

    def __init__(self, folder: Path, phrases: list[str], sensitivity: float) -> None:
        import sentencepiece
        import sherpa_onnx

        model = folder / models.KWS
        pieces = sentencepiece.SentencePieceProcessor(model_file=str(model / "bpe.model"))
        # Sensitivity 0..1 maps to a threshold: higher sensitivity needs less certainty.
        threshold = round(0.15 - 0.13 * sensitivity, 3)
        known = {line.split()[0] for line in (model / "tokens.txt").read_text(encoding="utf-8").splitlines() if line}
        lines = []
        for phrase in phrases:
            tokens = pieces.encode(phrase.upper(), out_type=str)
            if not tokens or any(t not in known for t in tokens):
                raise ValueError(f"the wake phrase {phrase!r} has characters the model can't hear; use plain words")
            lines.append(f"{' '.join(tokens)} :2.0 #{threshold} @{phrase.replace(' ', '_')}")
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("\n".join(lines))
        self._spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(model / "tokens.txt"),
            encoder=_one(model, "encoder*.int8.onnx"),
            decoder=_one(model, "decoder*64.onnx"),
            joiner=_one(model, "joiner*.int8.onnx"),
            keywords_file=f.name,
            num_threads=1,
            max_active_paths=8,
        )
        Path(f.name).unlink(missing_ok=True)
        self._stream = self._spotter.create_stream()

    def feed(self, samples: np.ndarray) -> str:
        """Returns the phrase that was just heard, or an empty string."""
        self._stream.accept_waveform(RATE, samples)
        while self._spotter.is_ready(self._stream):
            self._spotter.decode_stream(self._stream)
            heard = self._spotter.get_result(self._stream)
            if heard:
                self._spotter.reset_stream(self._stream)
                return str(heard).replace("_", " ")
        return ""

    def reset(self) -> None:
        self._stream = self._spotter.create_stream()


def _bones(word: str) -> str:
    """The consonants of a word, without doubles: buddy, body and Bodhi all give bd."""
    flat = "".join(c for c in unicodedata.normalize("NFD", word.lower()) if c.isalpha())
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouyhw]", "", flat))


def _within(small: str, big: str) -> bool:
    rest = iter(big)
    return all(c in rest for c in small)


def after_wake(text: str, phrases: list[str]) -> str | None:
    """What was said after the wake phrase, or None when the text doesn't start with it."""
    words = text.split()
    for phrase in phrases:
        wanted = phrase.lower().split()
        if len(words) < len(wanted):
            continue
        for mine, theirs in zip(wanted, words, strict=False):
            heard = re.sub(r"\W", "", theirs.lower())
            if mine == heard or (mine in GREETINGS and heard in GREETINGS):
                continue
            a, b = _bones(mine), _bones(heard)
            if not (len(a) >= 2 and b[:1] == a[0] and len(b) <= len(a) + 1 and _within(a, b)):
                break
        else:
            return " ".join(words[len(wanted):]).lstrip(" ,.!?")
    return None


class SpeechGate:
    """Cuts a stream of sound into utterances, with a little air at both ends so no syllable is lost."""

    BEFORE, AFTER, LONGEST = 0.7, 0.35, 45.0
    HANG = 0.25  # the detector itself waits this long before it calls it silence

    def __init__(self, folder: Path, pause_seconds: float) -> None:
        import sherpa_onnx

        c = sherpa_onnx.VadModelConfig()
        c.silero_vad.model = str(folder / "silero_vad.onnx")
        c.silero_vad.threshold = 0.4
        c.silero_vad.min_silence_duration = self.HANG
        c.silero_vad.min_speech_duration = 0.15
        c.silero_vad.max_speech_duration = self.LONGEST
        c.sample_rate = RATE
        self._vad = sherpa_onnx.VoiceActivityDetector(c, buffer_size_in_seconds=60)
        self._pause = pause_seconds
        self._before: deque[np.ndarray] = deque()
        self._sound: list[np.ndarray] = []
        self._silence = 0.0

    @property
    def talking(self) -> bool:
        return bool(self._sound)

    @property
    def so_far(self) -> np.ndarray:
        return np.concatenate(self._sound) if self._sound else np.zeros(0, np.float32)

    def set_pause(self, seconds: float) -> None:
        self._pause = seconds

    def reset(self) -> None:
        self._vad.reset()
        self._before.clear()
        self._sound, self._silence = [], 0.0

    def feed(self, samples: np.ndarray) -> np.ndarray | None:
        """Returns a finished utterance, or None."""
        self._vad.accept_waveform(samples)
        while not self._vad.empty():
            self._vad.pop()
        speech = self._vad.is_speech_detected()
        if not self._sound:
            self._before.append(samples)
            while sum(map(len, self._before)) > self.BEFORE * RATE:
                self._before.popleft()
            if speech:
                self._sound, self._silence = list(self._before), 0.0
                self._before.clear()
            return None
        self._sound.append(samples)
        self._silence = 0.0 if speech else self._silence + len(samples) / RATE
        long = sum(map(len, self._sound)) > self.LONGEST * RATE
        if self._silence + self.HANG < self._pause and not long:
            return None
        sound, spare = self.so_far, int(max(0.0, self._silence + self.HANG - self.AFTER) * RATE)
        self._sound, self._silence = [], 0.0
        return sound[:-spare] if spare else sound


class Transcriber:
    """Speech to text in the house. Handles English and French without being told which."""

    def __init__(self, folder: Path, cfg: Speech) -> None:
        import sherpa_onnx

        model = folder / models.PARAKEET
        self._model = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=_one(model, "encoder*.onnx"),
            decoder=_one(model, "decoder*.onnx"),
            joiner=_one(model, "joiner*.onnx"),
            tokens=str(model / "tokens.txt"),
            num_threads=cfg.threads,
            model_type="nemo_transducer",
        )

    def __call__(self, samples: np.ndarray) -> str:
        stream = self._model.create_stream()
        # A little silence at each end; models trained on whole sentences clip words at a hard edge.
        pad = np.zeros(int(RATE * 0.25), dtype=np.float32)
        stream.accept_waveform(RATE, np.concatenate([pad, samples, pad]))
        self._model.decode_stream(stream)
        return str(stream.result.text).strip()


class WithFrench:
    """Hears both languages, and on request listens with French ears.

    The recogniser guesses the language from what it hears, and three short words aren't much: "à demain" comes out as
    "I demon". A sentence of French played to it first settles the question.
    """

    LEAD = "Écoutez bien, et répétez après moi."

    def __init__(self, hear: Callable[[np.ndarray], str], make: Callable[[Phrase], tuple[np.ndarray, int]]) -> None:
        self._hear, self._make = hear, make
        self._lead: np.ndarray | None = None

    def __call__(self, samples: np.ndarray, lang: str = "") -> str:
        if lang != "fr":
            return self._hear(samples)
        if self._lead is None:
            sound, rate = self._make(Phrase(self.LEAD, "fr"))
            self._lead = np.concatenate([at_16k(sound, rate), np.zeros(int(RATE * 0.3), dtype=np.float32)])
        text = self._hear(np.concatenate([self._lead, samples]).astype(np.float32))
        parts = re.split(r"apr[eè]s moi\W*", text, maxsplit=1, flags=re.IGNORECASE)
        return parts[1].strip() if len(parts) == 2 else self._hear(samples)


def as_wav(samples: np.ndarray, rate: int = RATE) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


def from_wav(raw: bytes) -> tuple[np.ndarray, int]:
    """16-bit WAV, any number of channels, as one channel of floats."""
    with wave.open(io.BytesIO(raw)) as w:
        if w.getsampwidth() != 2:
            raise ValueError("only 16-bit WAV is understood")
        sound = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        return np.asarray(sound.reshape(-1, w.getnchannels()).mean(axis=1), np.float32), w.getframerate()


def at_16k(samples: np.ndarray, rate: int) -> np.ndarray:
    if rate == RATE or not len(samples):
        return samples
    places = np.arange(0, len(samples) - 1, rate / RATE)
    return np.asarray(np.interp(places, np.arange(len(samples)), samples), np.float32)
