"""Moving like something alive, and never further, faster or harder than the body allows.

Angles are degrees as seen from the robot: pan is positive to its own left, tilt is positive upward. Zero is straight
ahead and level.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from ..config import Neck as NeckCfg
from . import dynamixel as d

log = logging.getLogger(__name__)

HZ = 50
TOO_HOT = 62  # the servo's own limit is 70
BLOCKED_DEGREES, BLOCKED_SECONDS, REST_SECONDS = 8.0, 0.9, 5.0
SLACK = 12.0  # degrees past the range that a head may be found at
WATCHDOG = 25  # x 20 ms: servos stop by themselves when the computer goes silent for half a second


@dataclass
class Joint:
    """Glides to its goal: eases in, has a top speed, brakes in time, and doesn't overshoot."""

    low: float
    high: float
    top_speed: float
    top_acceleration: float
    eagerness: float = 6.0  # how fast the last few degrees close, per second
    softness: float = 0.07  # seconds over which a push builds up
    at: float = 0.0
    speed: float = 0.0
    goal: float = 0.0
    _wish: float = 0.0

    def aim(self, angle: float) -> None:
        self.goal = min(self.high, max(self.low, angle))

    def step(self, dt: float, haste: float = 1.0) -> float:
        far = self.goal - self.at
        fastest = min(self.top_speed * haste, self.eagerness * haste * abs(far),
                      math.sqrt(1.2 * self.top_acceleration * abs(far)))
        wish = math.copysign(fastest, far)
        self._wish += (wish - self._wish) * min(1.0, dt / self.softness)
        # Never wish for more speed than there is still room to brake from.
        wish = max(-fastest, min(fastest, self._wish)) if self._wish * far > 0 else self._wish
        push = self.top_acceleration * dt
        self.speed += max(-push, min(push, wish - self.speed))
        self.at += self.speed * dt
        if not self.low <= self.at <= self.high:
            self.at, self.speed, self._wish = min(self.high, max(self.low, self.at)), 0.0, 0.0
        return self.at

    def hold(self, angle: float) -> None:
        self.at, self.speed, self._wish = min(self.high, max(self.low, angle)), 0.0, 0.0


# Small movements laid over wherever it is looking: (seconds, pan, tilt), each from the one before.
GESTURES: dict[str, list[tuple[float, float, float]]] = {
    "nod": [(0.20, 0, -7), (0.20, 0, 3), (0.20, 0, -4), (0.28, 0, 0)],
    "shake": [(0.20, 9, 0), (0.28, -9, 0), (0.26, 6, 0), (0.24, 0, 0)],
    "curious": [(0.38, 6, 7), (0.90, 6, 7), (0.45, 0, 0)],
    "perk": [(0.20, 0, 7), (0.45, 0, 4), (0.35, 0, 0)],
    "happy": [(0.20, 5, 5), (0.26, -5, 5), (0.26, 4, 5), (0.30, 0, 0)],
    "sad": [(0.70, 0, -9), (1.30, 0, -9), (0.80, 0, 0)],
    "wink": [(0.25, 0, 3), (0.35, 0, 0)],
}


def glide(part: float) -> float:
    """0 to 1 with a soft start and a soft landing."""
    return (1 - math.cos(math.pi * min(1.0, max(0.0, part)))) / 2


class Neck:
    """Two joints, a gesture on top, and the servos underneath. Without a bus it only pretends, for the simulator."""

    def __init__(self, cfg: NeckCfg, bus: d.Bus | None, on_trouble: Callable[[str], None] = lambda _: None) -> None:
        self._cfg, self._bus, self._on_trouble = cfg, bus, on_trouble
        self.pan = Joint(-cfg.pan_limit, cfg.pan_limit, cfg.max_speed, cfg.max_acceleration)
        self.tilt = Joint(-cfg.tilt_down, cfg.tilt_up, cfg.max_speed * 0.6, cfg.max_acceleration * 0.7)
        self._lock = threading.RLock()
        self._gesture: deque[tuple[float, float, float]] = deque()
        self._extra = self._from = (0.0, 0.0)
        self._elapsed = 0.0
        self._history: deque[tuple[float, float, float]] = deque(maxlen=HZ * 2)
        self._limp_until = 0.0
        self._blocked: dict[int, float] = {}
        self._turns: dict[int, int] = {}
        self._count = 0
        self.asleep = False
        self.trouble = ""

    # -- what the rest of the robot uses ----------------------------------------------------------

    def look(self, pan: float, tilt: float) -> None:
        with self._lock:
            if not self.asleep:
                self.pan.aim(pan)
                self.tilt.aim(tilt)

    def gesture(self, name: str) -> None:
        with self._lock:
            if name in GESTURES and not self.asleep and not self._gesture:
                self._gesture.extend(GESTURES[name])
                self._from, self._elapsed = self._extra, 0.0

    def sleep(self, asleep: bool) -> None:
        with self._lock:
            self.asleep = asleep
            self._gesture.clear()
            self._extra = (0.0, 0.0)
            if asleep:
                self.pan.aim(0)
                self.tilt.aim(-self._cfg.tilt_down)
            else:
                self.tilt.aim(5)

    def where(self, at: float | None = None) -> tuple[float, float]:
        """Where the head was pointing at a moment in the last two seconds. The camera needs the past, because a
        picture is already a little old by the time it has been looked at."""
        with self._lock:
            if at is None or not self._history:
                return self.pan.at + self._extra[0], self.tilt.at + self._extra[1]
            _, pan, tilt = min(self._history, key=lambda h: abs(h[0] - at))
            return pan, tilt

    @property
    def limp(self) -> bool:
        return time.monotonic() < self._limp_until

    # -- the servos -------------------------------------------------------------------------------

    def _joints(self) -> list[tuple[str, int, int, Joint, int]]:
        c = self._cfg
        return [("pan", c.pan_id, c.pan_sign, self.pan, c.pan_current_ma),
                ("tilt", c.tilt_id, c.tilt_sign, self.tilt, c.tilt_current_ma)]

    @staticmethod
    def counts(sign: int, angle: float) -> int:
        return round(d.MIDDLE + sign * angle * d.COUNTS_PER_DEGREE)

    @staticmethod
    def angle(sign: int, counts: int) -> float:
        return (counts - d.MIDDLE) / d.COUNTS_PER_DEGREE * sign

    def _real(self, servo: int, sign: int) -> float:
        assert self._bus is not None
        return self.angle(sign, self._bus.read(servo, d.PRESENT_POSITION) - self._turns.get(servo, 0))

    def prepare(self) -> None:
        """Set the servos up. The head stays where it is: nothing jumps at power-on."""
        if self._bus is None:
            return
        for name, servo, sign, joint, current in self._joints():
            model = self._bus.ping(servo)
            if model is None:
                raise d.ServoError(f"the {name} servo (number {servo}) isn't answering")
            if model != d.MODEL:
                raise d.ServoError(f"the {name} servo is model {model}, not an XL330-M288")
            self._bus.write(servo, d.BUS_WATCHDOG, 0)
            self._bus.write(servo, d.TORQUE_ENABLE, 0)
            # Gentle mode: it holds a position, but only as hard as Goal Current allows. A hand always wins.
            self._bus.keep(servo, d.OPERATING_MODE, d.CURRENT_BASED_POSITION)
            self._bus.keep(servo, d.RETURN_DELAY, 25)
            self._bus.keep(servo, d.CURRENT_LIMIT, current)  # stays in the servo, even if this program stops
            self._bus.write(servo, d.GOAL_CURRENT, current)
            self._bus.write(servo, d.PROFILE_VELOCITY, 0)  # the easing happens here, not in the servo
            self._bus.write(servo, d.PROFILE_ACCELERATION, 0)
            # After a power cut a servo only knows its place within one turn. A head left at 140 degrees can read as
            # -220, and going "back" from there would wind up the wires. The neck never turns past 180, so that's enough
            # to work out which turn it is really on.
            read = self._bus.read(servo, d.PRESENT_POSITION)
            self._turns[servo] = round((read - d.MIDDLE) / d.COUNTS_PER_TURN) * d.COUNTS_PER_TURN
            angle = self.angle(sign, read - self._turns[servo])
            if not joint.low - SLACK <= angle <= joint.high + SLACK:
                raise d.ServoError(f"the {name} joint reads {angle:.0f} degrees, which is outside its range. Point the "
                                   "head forward by hand and restart, or run: deskbuddy calibrate neck")
            joint.hold(angle)
            joint.aim(0)
        self._send()
        self._stiffen()

    def _stiffen(self) -> None:
        assert self._bus is not None
        for _, servo, _, _, _ in self._joints():
            self._bus.write(servo, d.TORQUE_ENABLE, 1)
            self._bus.write(servo, d.BUS_WATCHDOG, WATCHDOG)

    def relax(self) -> None:
        if self._bus is None:
            return
        for name, servo, _, _, _ in self._joints():
            try:
                self._bus.write(servo, d.BUS_WATCHDOG, 0)
                self._bus.write(servo, d.TORQUE_ENABLE, 0)
            except (d.ServoError, OSError):
                log.warning("could not relax the %s servo", name)

    def close(self) -> None:
        self.relax()
        if self._bus is not None:
            self._bus.close()

    # -- fifty times a second ---------------------------------------------------------------------

    def tick(self, dt: float, now: float) -> None:
        with self._lock:
            limp = now < self._limp_until
            if not limp:
                haste = 0.4 if self.asleep else 1.0
                self.pan.step(dt, haste)
                self.tilt.step(dt, haste)
                self._play_gesture(dt)
            pan, tilt = self._aim()
            self._history.append((now, pan, tilt))
        if self._bus is None or limp:
            return
        if self._limp_until:
            self._take_hold()
        self._send()
        self._count += 1
        if self._count % 5 == 0:
            self._check(now, self._joints()[self._count // 5 % 2])

    def _play_gesture(self, dt: float) -> None:
        if not self._gesture:
            return
        self._elapsed += dt
        length, pan, tilt = self._gesture[0]
        ease = glide(self._elapsed / length)
        self._extra = (self._from[0] + (pan - self._from[0]) * ease, self._from[1] + (tilt - self._from[1]) * ease)
        if self._elapsed >= length:
            self._gesture.popleft()
            self._from, self._elapsed = (pan, tilt), 0.0

    def _aim(self) -> tuple[float, float]:
        return (min(self.pan.high, max(self.pan.low, self.pan.at + self._extra[0])),
                min(self.tilt.high, max(self.tilt.low, self.tilt.at + self._extra[1])))

    def _send(self) -> None:
        assert self._bus is not None
        self._bus.aim({servo: self.counts(sign, angle) + self._turns.get(servo, 0) for (_, servo, sign, _, _), angle in
                       zip(self._joints(), self._aim(), strict=True)})

    def _check(self, now: float, which: tuple[str, int, int, Joint, int]) -> None:
        """Let go when a joint is hot, faulty, or held by something or someone."""
        assert self._bus is not None
        name, servo, sign, _, _ = which
        fault = self._bus.trouble(servo)
        if fault:
            self._say(f"My {name} motor has stopped: {fault}. It needs switching off and on.")
            self._let_go(now, 3600)
            return
        if self._bus.read(servo, d.PRESENT_TEMPERATURE) >= TOO_HOT:
            self._say("My neck is warm, so I'm resting it for a few minutes.")
            self._let_go(now, 300)
            return
        real = self._real(servo, sign)
        if abs(real - self._aim()[name == "tilt"]) < BLOCKED_DEGREES:
            self._blocked.pop(servo, None)
            self.trouble = ""
            return
        if now - self._blocked.setdefault(servo, now) > BLOCKED_SECONDS:
            log.info("%s is held at %.0f degrees: letting go", name, real)
            self._let_go(now, REST_SECONDS)

    def _let_go(self, now: float, seconds: float) -> None:
        self._blocked.clear()
        self._limp_until = now + seconds
        self.relax()

    def _take_hold(self) -> None:
        """Carry on from wherever the head was left."""
        assert self._bus is not None
        self._limp_until = 0.0
        for _, servo, sign, joint, _ in self._joints():
            real = self._real(servo, sign)
            with self._lock:
                joint.hold(real)
                self._extra = (0.0, 0.0)
        self._send()
        self._stiffen()

    def _say(self, trouble: str) -> None:
        if trouble != self.trouble:
            self.trouble = trouble
            log.warning(trouble)
            self._on_trouble(trouble)
