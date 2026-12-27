"""Measuring this one robot: which way its motors turn, where its nose is for the microphones, how wide it sees.

Each step writes what it found to found.yaml, so a robot is calibrated once and stays so.
"""

from __future__ import annotations

import math
import statistics
import time
from collections.abc import Callable
from typing import Any

from ..config import Config, keep, models_dir
from . import dynamixel as d
from .attention import wrap

Say = Callable[[str], None]
Ask = Callable[[str], str]


def middle_of(angles: list[int]) -> float:
    """The average direction. 359 and 1 give 0, not 180."""
    x = sum(math.cos(math.radians(a)) for a in angles)
    y = sum(math.sin(math.radians(a)) for a in angles)
    if math.hypot(x, y) < 0.5 * len(angles):
        raise SystemExit("The directions were all over the place. Try again in a quieter room, a metre away.")
    return math.degrees(math.atan2(y, x)) % 360


def new_servo(cfg: Config, role: str, say: Say = print) -> None:
    """A servo leaves the factory as number 1 at 57,600 baud. Give it its own number, one servo at a time."""
    n = cfg.robot.neck
    want = {"pan": n.pan_id, "tilt": n.tilt_id}[role]
    for baud in (57_600, n.baud):
        bus = d.Bus.open(n.port, baud, n.echo)
        found = [i for i in range(1, 11) if bus.ping(i) is not None]
        if not found:
            bus.close()
            continue
        if len(found) > 1:
            raise SystemExit(f"I found {len(found)} servos. Connect only the {role} servo.")
        servo = found[0]
        bus.write(servo, d.TORQUE_ENABLE, 0)
        bus.keep(servo, d.ID, want)
        bus.keep(want, d.BAUD, d.BAUDS[n.baud])
        bus.close()
        time.sleep(0.3)
        bus = d.Bus.open(n.port, n.baud, n.echo)
        try:
            if bus.ping(want) != d.MODEL:
                raise SystemExit("It stopped answering after the change. Switch its power off and on, and try again.")
            _to_the_middle(bus, want)
        finally:
            bus.close()
        say(f"This is now the {role} servo: number {want} at {n.baud:,} baud. Write {role.upper()} on it.\n"
            "It stands at its middle now. Don't turn the horn until it is screwed in.")
        return
    raise SystemExit("No servo answered. Check its power, and that the plug is in the right way round.")


def _to_the_middle(bus: d.Bus, servo: int, patience: float = 6) -> None:
    """Turned slowly to the middle of its travel, so that the head faces forward with the horn as it is."""
    bus.keep(servo, d.OPERATING_MODE, d.CURRENT_BASED_POSITION)
    bus.write(servo, d.GOAL_CURRENT, 300)
    bus.write(servo, d.PROFILE_VELOCITY, 40)  # about 9 turns a minute
    bus.write(servo, d.TORQUE_ENABLE, 1)
    bus.write(servo, d.GOAL_POSITION, d.MIDDLE)
    until = time.monotonic() + patience
    while abs(bus.read(servo, d.PRESENT_POSITION) - d.MIDDLE) > 12 and time.monotonic() < until:
        time.sleep(0.05)
    bus.write(servo, d.TORQUE_ENABLE, 0)


HOMING_OFFSET = (20, 4)


def neck(cfg: Config, say: Say = print, ask: Ask = input) -> None:
    n = cfg.robot.neck
    bus = d.Bus.open(n.port, n.baud, n.echo)
    try:
        servos = {"pan": n.pan_id, "tilt": n.tilt_id}
        for servo in servos.values():
            bus.write(servo, d.TORQUE_ENABLE, 0)
            bus.keep(servo, d.OPERATING_MODE, d.CURRENT_BASED_POSITION)
        ask("The head is loose now. Point it straight ahead and level, hold it there, and press Enter. ")
        for name, servo in servos.items():
            bus.write(servo, HOMING_OFFSET, 0)
            time.sleep(0.05)
            offset = d.MIDDLE - bus.read(servo, d.PRESENT_POSITION) % d.COUNTS_PER_TURN
            if abs(offset) > 1024:
                raise SystemExit(f"The {name} horn is more than a quarter turn off. Take it off, turn it, and try again.")
            bus.write(servo, HOMING_OFFSET, offset)
        time.sleep(0.05)
        signs = {}
        for name, words in (("pan", "Turn the head to ITS left (your right when you face it)"),
                            ("tilt", "Tilt the face up")):
            before = bus.read(servos[name], d.PRESENT_POSITION)
            ask(f"{words}, hold it, and press Enter. ")
            moved = bus.read(servos[name], d.PRESENT_POSITION) - before
            if abs(moved) < 100:
                raise SystemExit("It hardly moved. Try again, and turn it a bit further.")
            signs[f"{name}_sign"] = 1 if moved > 0 else -1
    finally:
        bus.close()
    keep(robot={"neck": signs})
    say("The neck knows where the middle is and which way is left and up.")


def ears(cfg: Config, mics: Any, say: Say = print, ask: Ask = input, seconds: float = 6) -> None:
    def listen(where: str) -> float:
        ask(f"Stand a metre away, {where}. Press Enter, then read something aloud until I say stop. ")
        got, end = [], time.monotonic() + seconds
        while time.monotonic() < end:
            degrees, speaking = mics.direction()
            if speaking:
                got.append(degrees)
            time.sleep(0.1)
        say("Stop.")
        if len(got) < 10:
            raise SystemExit("I hardly heard any speech. Come a bit closer and try again.")
        return middle_of(got)

    front = listen("straight in front of the robot")
    left = listen("to ITS left (your right when you face it)")
    turned = wrap(left - front)
    if not 45 <= abs(turned) <= 135:
        raise SystemExit(f"Those two places were {abs(turned):.0f} degrees apart, but should be about 90. Try again.")
    sign = 1 if turned > 0 else -1
    keep(robot={"mic_board": {"sign": sign, "zero_offset": round(wrap(-sign * front), 1)}})
    say(f"Done: voices from the front read as 0 and from its left as {abs(turned):.0f}.")


def eyes(cfg: Config, say: Say = print, ask: Ask = input) -> None:
    """How wide the lens sees. It looks at a face that keeps still, turns by a known amount, and measures the jump."""
    from .motion import HZ, Neck
    from .vision import FaceFinder, Webcam

    n = cfg.robot.neck
    head = Neck(n, d.Bus.open(n.port, n.baud, n.echo))
    camera, finder = Webcam(cfg.robot.eyes.camera), FaceFinder(models_dir(), False)
    ask("Sit still about a metre in front of the robot and press Enter. The head will turn a little. ")
    head.prepare()
    seen: dict[int, float] = {}
    try:
        for angle in (-12, 12):
            head.look(angle, 6)
            for i in range(HZ * 2):
                head.tick(1 / HZ, time.monotonic())
                time.sleep(1 / HZ)
                if i % 10 == 0:
                    camera.frame()
            places = []
            for _ in range(12):
                picture = camera.frame()
                rows: Any = finder.find(picture) if picture is not None else []
                if picture is not None and len(rows) == 1:
                    places.append((rows[0][0] + rows[0][2] / 2) / picture.shape[1] - 0.5)
            if len(places) < 6:
                raise SystemExit("I couldn't see exactly one face all the time. More light helps.")
            seen[angle] = statistics.median(places)
    finally:
        head.close()
        camera.close()
    wide = field_of_view(seen[-12], seen[12], 24)
    keep(robot={"eyes": {"horizontal_fov": round(wide, 1),
                         "vertical_fov": round(math.degrees(2 * math.atan(math.tan(math.radians(wide / 2)) * 9 / 16)), 1)}})
    say(f"The camera sees {wide:.0f} degrees from side to side.")


def field_of_view(first: float, second: float, turned: float) -> float:
    """From where a still face appeared (parts of the picture's width from its middle) before and after a turn."""
    if abs(second - first) < 0.02:
        raise SystemExit("The picture hardly changed. Is the camera's cable free?")
    low, high = 20.0, 160.0
    for _ in range(50):
        wide = (low + high) / 2
        f = 0.5 / math.tan(math.radians(wide / 2))
        shift = abs(math.degrees(math.atan(second / f)) - math.degrees(math.atan(first / f)))
        low, high = (wide, high) if shift < turned else (low, wide)
    if not 25 < wide < 150:
        raise SystemExit("That result makes no sense. Try again and sit still.")
    return wide


def ring(cfg: Config, say: Say = print, ask: Ask = input) -> None:
    from .lights import GlowRing

    leds, at, direction = cfg.robot.ring.leds, 0, 1
    glow = GlowRing.open(cfg.robot.ring.model_copy(update={"front": 0, "direction": 1}))
    dark = (0.0, 0.0, 0.0)
    say("One light is on. Type a number to move it that many places (like 5 or -3), or press Enter when it is at the nose.")
    while True:
        glow.show([(1.0, 1.0, 1.0) if i == at else dark for i in range(leds)])
        moved = ask("> ").strip()
        if not moved:
            break
        try:
            at = (at + int(moved)) % leds
        except ValueError:
            say("Just a number, or Enter.")
    glow.show([(1.0, 1.0, 1.0) if i == at else (0.0, 1.0, 0.0) if (i - at) % leds in range(1, 8) else dark
               for i in range(leds)])
    direction = 1 if ask("Is the green part on ITS left (your right)? y/n ").strip().lower().startswith("y") else -1
    glow.show([dark] * leds)
    keep(robot={"ring": {"front": at, "direction": direction}})
    say("The ring knows where the nose is.")


def voice(cfg: Config, say: Say = print, ask: Ask = input, card: Any = None) -> None:
    """Finds the loudest setting that stays inside the power budget. Needs a meter in the 12 V wire of the sound board."""
    import threading

    import numpy as np

    from ..speech.speak import SoundCard

    rate, part = 48_000, 0.2
    tone = np.sin(2 * np.pi * 440 * np.arange(rate * 3) / rate).astype(np.float32)
    player = card or SoundCard(cfg.robot.audio.model_copy(update={"loudest": 1.0}))
    say("Put a meter that reads amps into the 12 V wire of the microphone board. You will hear three seconds of tone.")
    say("Type u for louder, d for quieter. Press Enter at the loudest one that stays at 0.30 A or less and sounds clean.")
    while True:
        say(f"Now at {part:.2f}.")
        player.play(tone, rate, threading.Event(), lambda _: None, lambda: part)  # noqa: B023
        answer = ask("> ").strip().lower()
        if not answer:
            break
        part = min(1.0, max(0.05, round(part + (0.05 if answer.startswith("u") else -0.05), 2)))
    player.close()
    keep(robot={"audio": {"loudest": part}})
    say(f"Full volume now stops at {part:.2f} of what the amplifier can do.")
