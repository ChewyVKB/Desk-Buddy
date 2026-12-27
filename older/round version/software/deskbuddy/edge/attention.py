"""Deciding who to look at, from what the camera sees and where the microphones hear speech.

Everything here is in room angles (degrees from straight ahead of the base), so a person stays in the same place while
the head turns.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


@dataclass
class Face:
    pan: float
    tilt: float
    size: float  # the face's height as a part of the picture
    name: str = ""


@dataclass
class Person:
    pan: float
    tilt: float
    size: float
    seen: float
    voice: float = 0.0
    name: str = ""


def wrap(angle: float) -> float:
    return (angle + 180) % 360 - 180


def pixel_to_angles(x: float, y: float, width: int, height: int, hfov: float, vfov: float) -> tuple[float, float]:
    """Degrees left of centre and above centre for a point in the picture."""
    fx = width / 2 / math.tan(math.radians(hfov / 2))
    fy = height / 2 / math.tan(math.radians(vfov / 2))
    return -math.degrees(math.atan((x - width / 2) / fx)), -math.degrees(math.atan((y - height / 2) / fy))


@dataclass
class Attention:
    follow: str = "speaker"  # speaker, anyone, off
    reach: float = 150
    forget_after: float = 3.0
    same_person: float = 14.0
    voice_near_face: float = 24.0
    people: list[Person] = field(default_factory=list)
    target: Person | None = None
    _voice_at: float = -99.0
    _voice_pan: float = 0.0
    _voice_steady: int = 0
    _reason_to_switch: float = 0.0
    _searching_until: float = 0.0

    def saw(self, faces: list[Face], now: float) -> None:
        left = list(self.people)
        for face in sorted(faces, key=lambda f: -f.size):
            match = min(left, key=lambda p: abs(wrap(p.pan - face.pan)), default=None)
            if match and abs(wrap(match.pan - face.pan)) < self.same_person:
                left.remove(match)
                match.pan = wrap(match.pan + 0.55 * wrap(face.pan - match.pan))
                match.tilt += 0.45 * (face.tilt - match.tilt)
                match.size, match.seen, match.name = face.size, now, face.name or match.name
            else:
                self.people.append(Person(face.pan, face.tilt, face.size, now, name=face.name))
        self.people = [p for p in self.people if now - p.seen < self.forget_after]
        if self.target not in self.people:
            self.target = None

    def heard(self, direction: float, speaking: bool, now: float) -> None:
        """A room angle from the microphones, ten times a second. One stray reading (a door, an echo) isn't enough."""
        for person in self.people:
            person.voice *= 0.9
        if not speaking:
            return
        direction = wrap(direction)
        near = abs(wrap(direction - self._voice_pan)) < 25 and now - self._voice_at < 1.5
        self._voice_steady = self._voice_steady + 1 if near else 1
        self._voice_pan = wrap(self._voice_pan + 0.4 * wrap(direction - self._voice_pan)) if near else direction
        self._voice_at = now
        speaker = min(self.people, key=lambda p: abs(wrap(p.pan - direction)), default=None)
        if speaker and abs(wrap(speaker.pan - direction)) < self.voice_near_face:
            speaker.voice = min(1.0, speaker.voice + 0.25)

    def choose(self, now: float, head: float = 0.0) -> tuple[float, float] | None:
        """Where to look, or None to stay put. `head` is where the head points now."""
        if self.follow == "off":
            return None
        if self.people:
            best = max(self.people, key=lambda p: self._interest(p, now))
            if self.target is None:
                self.target = best
            elif best is not self.target:
                # It changes who it looks at only when the reason lasts, or it would flicker between two people.
                self._reason_to_switch += self._interest(best, now) - self._interest(self.target, now)
                if self._reason_to_switch > 5.0:
                    self.target, self._reason_to_switch = best, 0.0
            else:
                self._reason_to_switch = 0.0
        else:
            self.target = None
        voice_fresh = now - self._voice_at < 1.0 and self._voice_steady >= 4
        if voice_fresh and self.follow == "speaker":
            seen = any(abs(wrap(p.pan - self._voice_pan)) < self.voice_near_face for p in self.people)
            if not seen and (self.target is None or self.target.voice < 0.4):
                self._searching_until = now + 2.0
        if now < self._searching_until and not (self.target and self.target.voice >= 0.4):
            # Someone is talking where it can't see: turn toward them, and the camera will find the face.
            return self.within_reach(self._voice_pan, head), 8.0
        if self.target is None:
            return None
        return self.within_reach(self.target.pan, head), self.target.tilt

    def within_reach(self, pan: float, head: float) -> float:
        """The neck can't look straight behind. There it waits at the side it is already on, so somebody walking
        around the back doesn't make it swing all the way round."""
        if abs(pan) <= self.reach:
            return pan
        return math.copysign(self.reach, head if abs(head) > 45 else pan)

    def _interest(self, person: Person, now: float) -> float:
        voice = person.voice * 2 if self.follow == "speaker" else 0.0
        # Somebody who is no longer seen there has probably moved, and is one of the others now.
        gone = max(0.0, now - person.seen - 0.4)
        return voice + min(0.6, person.size * 2) + (0.25 if person is self.target else 0.0) - gone


@dataclass
class Glances:
    """Now and then it looks around a little. Nothing alive holds perfectly still."""

    _until: float = 0.0
    _at: tuple[float, float] = (0.0, 4.0)

    def now(self, now: float) -> tuple[float, float]:
        if now > self._until:
            self._until = now + random.uniform(6, 18)
            self._at = (random.gauss(0, 14), random.uniform(-2, 9)) if random.random() < 0.6 else (0.0, 4.0)
        return self._at


@dataclass
class Settle:
    """Eyes first, head second. Small moves are left to the eyes on the screen, so the motors rest most of the time and
    a face that sways a little doesn't make the head tremble."""

    start: float = 7.0
    stop: float = 1.2
    moving: bool = False
    goal: tuple[float, float] = (0.0, 0.0)

    def head_goal(self, wanted: tuple[float, float], head: tuple[float, float]) -> tuple[float, float]:
        off = math.hypot(wanted[0] - head[0], wanted[1] - head[1])
        if self.moving:
            self.goal = wanted
            self.moving = off > self.stop
        elif off > self.start:
            self.moving, self.goal = True, wanted
        return self.goal
