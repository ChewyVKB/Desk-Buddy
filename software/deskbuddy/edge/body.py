"""One steady loop that joins the senses to the neck, the gaze on the screen and the glow ring."""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable
from typing import Any

from ..config import Robot
from .attention import Attention, Face, Glances, Settle, wrap
from .dynamixel import ServoError
from .lights import picture
from .motion import HZ, Neck

log = logging.getLogger(__name__)
LISTENS_EVERY = 0.1  # the board gives a new direction about ten times a second


class Body:
    def __init__(self, cfg: Robot, neck: Neck, *, mics: Any = None, ring: Any = None,
                 on_gaze: Callable[[float, float, bool], None] = lambda *_: None) -> None:
        self.cfg, self.neck, self.mics, self.ring = cfg, neck, mics, ring
        self.attention = Attention(follow=cfg.eyes.follow, reach=cfg.neck.pan_limit)
        self.glances, self.settle = Glances(), Settle()
        self._on_gaze = on_gaze
        self._lock = threading.Lock()
        self._running = False
        self._next_listen = self._next_gaze = self._next_light = 0.0
        self._last_seen = -999.0
        self._down_until = 0.0
        self.mode, self.french, self.alert, self.level = "idle", False, False, 0.0
        self.direction = 0.0

    # -- what it is told --------------------------------------------------------------------------

    def saw(self, faces: list[Face], taken: float) -> None:
        with self._lock:
            self.attention.saw(faces, taken)
            if faces:
                self._last_seen = taken

    def heard(self, direction: float, speaking: bool, now: float) -> None:
        """While it talks itself, what it hears is mostly its own voice."""
        with self._lock:
            self.attention.heard(direction, speaking and self.mode != "speaking", now)

    def someone(self, now: float | None = None) -> bool:
        return (time.monotonic() if now is None else now) - self._last_seen < 180

    def names(self) -> list[str]:
        with self._lock:
            return sorted({p.name for p in self.attention.people if p.name})

    def gesture(self, name: str) -> None:
        self.neck.gesture(name)

    # -- the loop ---------------------------------------------------------------------------------

    def start(self) -> None:
        self._running = True
        threading.Thread(target=self._loop, daemon=True, name="body").start()

    def stop(self) -> None:
        self._running = False
        time.sleep(3 / HZ)
        self.neck.close()
        if self.ring:
            self.ring.off()

    def _loop(self) -> None:
        period = 1 / HZ
        ready = False
        due = last = time.monotonic()
        while self._running:
            now = time.monotonic()
            try:
                if not ready and now >= self._down_until:
                    self.neck.prepare()
                    ready = True
                self.tick(min(0.06, now - last), now, move=ready)
            except (ServoError, OSError) as exc:
                self.neck._say(f"My neck isn't answering: {exc}.")
                ready, self._down_until = False, now + 5
            except Exception:
                log.exception("the body stumbled")
                time.sleep(1)
            last = now
            due = max(due + period, time.monotonic())
            time.sleep(max(0.0, due - time.monotonic()))

    def tick(self, dt: float, now: float, move: bool = True) -> None:
        self._listen(now)
        head = self.neck.where()
        with self._lock:
            wanted = self.attention.choose(now, head[0])
        looking = wanted is not None
        resting = self.mode in ("idle", "thinking") and not looking
        eyes_on = wanted or (self.glances.now(now) if resting else (head[0], 4.0))
        self.neck.look(*self.settle.head_goal(eyes_on, head))
        if move:
            self.neck.tick(dt, now)
        self._gaze(now, eyes_on, looking)
        self._light(now)

    def _listen(self, now: float) -> None:
        if self.mics is None or self.mode == "private" or now < self._next_listen:
            return
        self._next_listen = now + LISTENS_EVERY
        try:
            degrees, speaking = self.mics.direction()
        except Exception as exc:
            log.warning("the microphone board stopped answering: %s", exc)
            self._next_listen = now + 5
            return
        board = self.cfg.mic_board
        # The ring of microphones sits in the base and does not turn, so this is a room angle already.
        self.direction = wrap(board.sign * degrees + board.zero_offset)
        self.heard(self.direction, speaking, now)

    def _gaze(self, now: float, target: tuple[float, float], looking: bool) -> None:
        """The eyes on the screen get there first; the head follows and the eyes come back to the middle."""
        if now < self._next_gaze:
            return
        self._next_gaze = now + 1 / 25
        pan, tilt = self.neck.where()
        self._on_gaze(math.tanh(wrap(target[0] - pan) / 18), math.tanh((target[1] - tilt) / 14), looking)

    def _light(self, now: float) -> None:
        if self.ring is None or now < self._next_light:
            return
        self._next_light = now + 1 / 30
        self.ring.show(picture(self.mode, now, self.cfg.ring.leds, french=self.french, level=self.level,
                               direction=self.direction, alert=self.alert))
