"""The microphone thread. It is either waiting for the wake phrase or listening to you."""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ..speech.listen import RATE

log = logging.getLogger(__name__)
BLOCK = 1600  # a tenth of a second


class HearsWake(Protocol):
    def feed(self, samples: np.ndarray) -> str: ...
    def reset(self) -> None: ...


class HearsSpeech(Protocol):
    @property
    def talking(self) -> bool: ...
    @property
    def so_far(self) -> np.ndarray: ...
    def feed(self, samples: np.ndarray) -> np.ndarray | None: ...
    def reset(self) -> None: ...
    def set_pause(self, seconds: float) -> None: ...


@dataclass
class Callbacks:
    woke: Callable[[], None]
    heard: Callable[[np.ndarray], None]
    gave_up: Callable[[], None]
    level: Callable[[float], None]


class Ears:
    """Feed it blocks of sound with `hear`. `start` connects it to a real microphone.

    Two things can wake it. A tiny model hears the wake phrase almost at once. When that misses, the speech
    recogniser takes a second look at how each new sentence begins. Until one of them wakes it, sound stays in
    memory for a few seconds and is then gone.
    """

    IDLE_PAUSE = 0.4  # while waiting, sentences are cut short quickly
    LOOK_AFTER = 1.9  # seconds of speech for the second look

    def __init__(self, wake: HearsWake, gate: HearsSpeech, calls: Callbacks, *, echo_cancelled: bool,
                 talking: Callable[[], bool], pause: float = 0.9, patience: float = 7.0,
                 second_look: Callable[[np.ndarray], bool] | None = None,
                 run: Callable[[Callable[[], None]], object] | None = None) -> None:
        self._wake, self._gate, self._calls = wake, gate, calls
        self._echo_cancelled = echo_cancelled
        self._talking = talking
        self._pause, self._patience = pause, patience
        self._second_look = second_look
        self._run = run or ThreadPoolExecutor(1, thread_name_prefix="second-look").submit
        self._looking = False
        self._looked = False  # at the sentence that is being spoken now
        self._lock = threading.Lock()
        self._listening = False
        self._deadline = 0.0
        self._clock = 0.0
        self.muted = False
        self._blocks: queue.Queue[np.ndarray] = queue.Queue(maxsize=100)
        self._running = False
        gate.set_pause(self.IDLE_PAUSE)

    @property
    def listening(self) -> bool:
        return self._listening

    def open(self, seconds: float, pause: float) -> None:
        """Listen for speech, giving up if nobody starts talking within `seconds`."""
        with self._lock:
            self._gate.set_pause(pause)
            if not self._listening:
                self._gate.reset()
            self._listening = True
            self._deadline = self._clock + seconds

    def close(self) -> None:
        with self._lock:
            self._rest()

    def _rest(self) -> None:
        self._listening = self._looked = False
        self._gate.set_pause(self.IDLE_PAUSE)
        self._gate.reset()
        self._wake.reset()

    def _wake_up(self) -> None:
        """Start listening. A sentence that is under way carries on, so nothing after the phrase is lost."""
        self._listening = True
        self._gate.set_pause(self._pause)
        self._deadline = self._clock + self._patience

    def hear(self, block: np.ndarray) -> None:
        with self._lock:
            self._clock += len(block) / RATE
            event, sound = self._step(block)
        # Callbacks run outside the lock, so they may call open() or close().
        if event == "woke":
            self._calls.woke()
        elif event == "heard" and sound is not None:
            self._calls.heard(sound)
        elif event == "gave_up":
            self._calls.gave_up()
        elif event == "look" and sound is not None:
            self._look(sound, finished=not self._gate.talking)

    def _step(self, block: np.ndarray) -> tuple[str, np.ndarray | None]:
        if self.muted:
            return "", None
        # Without echo cancelling, it would hear itself. So it covers its ears while it talks.
        if self._talking() and not self._echo_cancelled:
            if self._listening:
                self._deadline += len(block) / RATE
            return "", None
        sound = self._gate.feed(block)
        if not self._listening:
            if self._wake.feed(block):
                self._wake_up()
                return "woke", None
            if self._second_look is None or self._looking:
                return "", None
            if sound is not None:
                fresh, self._looked = not self._looked, False
                return ("look", sound) if fresh else ("", None)
            if self._gate.talking and not self._looked:
                so_far = self._gate.so_far
                if len(so_far) >= self.LOOK_AFTER * RATE:
                    self._looked = True
                    return "look", so_far
            return "", None
        self._calls.level(float(min(1.0, np.sqrt(np.mean(np.square(block))) * 12)))
        if sound is not None and len(sound):
            self._rest()
            return "heard", sound
        if not self._gate.talking and self._clock > self._deadline:
            self._rest()
            return "gave_up", None
        return "", None

    def _look(self, sound: np.ndarray, finished: bool) -> None:
        self._looking = True

        def work() -> None:
            try:
                yes = self._second_look is not None and self._second_look(sound)
            except Exception:
                log.exception("the second look failed")
                yes = False
            finally:
                self._looking = False
            if not yes:
                return
            with self._lock:
                if self._listening:
                    return
                if finished:
                    self._wake.reset()
                else:
                    self._wake_up()
            self._calls.woke()
            if finished:
                self._calls.heard(sound)

        self._run(work)

    def start(self, device: str) -> None:
        self._running = True
        threading.Thread(target=self._pump, daemon=True, name="ears").start()
        threading.Thread(target=self._record, args=(device or None,), daemon=True, name="microphone").start()

    def stop(self) -> None:
        self._running = False

    def _record(self, device: str | None) -> None:
        """Keep a microphone open, and reopen it if it is unplugged."""
        import sounddevice as sd

        def block(data: np.ndarray, _frames: int, _time: object, status: object) -> None:
            if status:
                log.debug("microphone: %s", status)
            try:
                self._blocks.put_nowait(data[:, 0].copy())
            except queue.Full:
                pass

        while self._running:
            try:
                channels = min(2, int(sd.query_devices(device, "input")["max_input_channels"]))
                with sd.InputStream(samplerate=RATE, blocksize=BLOCK, channels=channels, dtype="float32",
                                    device=device, callback=block) as stream:
                    log.info("microphone open: %s", sd.query_devices(stream.device)["name"])
                    while self._running and stream.active:
                        time.sleep(0.5)
            except Exception as exc:
                log.warning("microphone unavailable (%s); trying again in 5 seconds", exc)
                time.sleep(5)

    def _pump(self) -> None:
        while self._running:
            try:
                block = self._blocks.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self.hear(block)
            except Exception:
                log.exception("the ears stumbled")
