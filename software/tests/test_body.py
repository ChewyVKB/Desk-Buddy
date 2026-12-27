"""The neck, tested against pretend servos that speak the real protocol, and in a pretend room."""

from __future__ import annotations

import math
import random
import struct

import numpy as np
import pytest

from deskbuddy.config import Neck as NeckCfg
from deskbuddy.config import Ring, Robot
from deskbuddy.edge import dynamixel as d
from deskbuddy.edge import lights
from deskbuddy.edge.attention import Attention, Face, wrap
from deskbuddy.edge.body import Body
from deskbuddy.edge.micboard import MicBoard
from deskbuddy.edge.motion import GESTURES, HZ, Joint, Neck


class Servo:
    """An XL330 as seen from the wire: registers, a motor that takes time, and a hand that can hold it."""

    def __init__(self, id_: int, at: int = d.MIDDLE) -> None:
        self.reg = bytearray(256)
        self.id, self.position, self.held = id_, float(at), False
        self.set(d.MODEL_NUMBER, d.MODEL)
        self.set(d.PRESENT_TEMPERATURE, 31)
        self.set(d.OPERATING_MODE, 3)
        self.set(d.GOAL_POSITION, at)
        self.set(d.PRESENT_POSITION, at)
        self.kept = 0

    def set(self, what, value):
        self.reg[what[0]:what[0] + what[1]] = (value & (1 << 8 * what[1]) - 1).to_bytes(what[1], "little")

    def get(self, what):
        return d.number(bytes(self.reg[what[0]:what[0] + what[1]]))

    def move(self, dt):
        if self.get(d.TORQUE_ENABLE) and not self.held:
            gap = self.get(d.GOAL_POSITION) - self.position
            most = 618 * d.COUNTS_PER_DEGREE * dt  # 103 rpm
            self.position += max(-most, min(most, gap * min(1, dt * 40)))
        self.set(d.PRESENT_POSITION, round(self.position))


class PretendWire:
    """A one-wire bus with its echo."""

    def __init__(self, *servos: Servo, echo: bool = True) -> None:
        self.servos, self.echo, self.out, self.packets = {s.id: s for s in servos}, echo, bytearray(), []

    def reset_input_buffer(self): self.out.clear()
    def close(self): ...

    def read(self, size):
        got = bytes(self.out[:size])
        del self.out[:size]
        return got

    def write(self, data):
        if self.echo:
            self.out += data
        assert struct.unpack("<H", data[-2:])[0] == d.crc16(data[:-2])
        id_, instruction, params = data[4], data[7], data[8:-2].replace(b"\xff\xff\xfd\xfd", b"\xff\xff\xfd")
        self.packets.append((id_, instruction, params))
        if instruction == d.SYNC_WRITE:
            address, size = struct.unpack("<HH", params[:4])
            for at in range(4, len(params), size + 1):
                self.servos[params[at]].reg[address:address + size] = params[at + 1:at + 1 + size]
            return
        servo = self.servos.get(id_)
        if servo is None:
            return
        error, answer = 0, b""
        if instruction == d.PING:
            answer = struct.pack("<HB", d.MODEL, 52)
        elif instruction == d.READ:
            address, size = struct.unpack("<HH", params)
            answer = bytes(servo.reg[address:address + size])
        elif instruction == d.WRITE:
            address = struct.unpack("<H", params[:2])[0]
            if address < 64 and servo.get(d.TORQUE_ENABLE):
                error = 7
            else:
                servo.kept += address < 64
                servo.reg[address:address + len(params) - 2] = params[2:]
        body = bytes([d.STATUS, error]) + answer
        head = d.HEADER + bytes([id_]) + struct.pack("<H", len(body) + 2)
        self.out += head + body + struct.pack("<H", d.crc16(head + body))


@pytest.fixture
def rig():
    pan, tilt = Servo(1), Servo(2)
    neck = Neck(NeckCfg(), d.Bus(PretendWire(pan, tilt), echo=True))
    return neck, pan, tilt


def run(neck, servos, seconds, now=0.0, each=lambda now: None):
    for _ in range(round(seconds * HZ)):
        now += 1 / HZ
        each(now)
        neck.tick(1 / HZ, now)
        for s in servos:
            s.move(1 / HZ)
    return now


# -- the protocol ---------------------------------------------------------------------------------


def test_the_ping_from_robotis_own_manual():
    assert d.packet(1, d.PING) == bytes.fromhex("fffffd000103000119 4e")


def test_the_header_is_never_repeated_inside_a_packet():
    raw = d.packet(1, d.WRITE, b"\x74\x00\xff\xff\xfd\x00")
    assert raw.count(b"\xff\xff\xfd") == 2 and b"\xff\xff\xfd\xfd\x00" in raw


@pytest.mark.parametrize("echo", [True, False])
def test_reading_and_writing(echo):
    bus = d.Bus(PretendWire(Servo(1), echo=echo), echo=echo)
    bus.write(1, d.GOAL_POSITION, -5)
    assert bus.read(1, d.GOAL_POSITION) == -5 and bus.ping(1) == 1200 and bus.ping(9) is None
    with pytest.raises(d.ServoError, match="didn't answer"):
        bus.read(9, d.PRESENT_POSITION)


def test_a_refusal_has_a_reason():
    servo = Servo(1)
    servo.set(d.TORQUE_ENABLE, 1)
    with pytest.raises(d.ServoError, match="not allowed now"):
        d.Bus(PretendWire(servo), echo=True).write(1, d.OPERATING_MODE, 5)


# -- one joint ------------------------------------------------------------------------------------


@pytest.mark.parametrize("far", [3, 20, 90, 300])
def test_a_joint_glides_without_overshoot(far):
    joint = Joint(-150, 150, 140, 420)
    joint.hold(-150)
    joint.aim(-150 + far)
    speeds, places = [0.0], []
    for _ in range(HZ * 6):
        places.append(joint.step(1 / HZ))
        speeds.append(joint.speed)
    pushes = np.abs(np.diff(speeds)) * HZ
    assert max(np.abs(speeds)) <= 140 + 1e-6 and max(pushes) <= 420 + 1e-6
    assert max(places) <= -150 + far + 0.35 and abs(places[-1] - (-150 + far)) < 0.1
    settled = next(i for i, p in enumerate(places) if abs(p - (-150 + far)) < 1) / HZ
    assert settled < {3: 0.7, 20: 1.0, 90: 1.6, 300: 3.0}[far]


def test_it_never_leaves_its_range(rig):
    neck, pan, tilt = rig
    neck.prepare()
    lows, highs = [0.0, 0.0], [0.0, 0.0]

    def wild(now):
        neck.look(random.uniform(-400, 400), random.uniform(-90, 90))
        neck.gesture(random.choice(list(GESTURES)))
        for i, s in enumerate((pan, tilt)):
            angle = neck.angle(1, s.get(d.GOAL_POSITION))
            lows[i], highs[i] = min(lows[i], angle), max(highs[i], angle)

    random.seed(3)
    run(neck, [pan, tilt], 40, each=wild)
    assert lows[0] >= -150.1 and highs[0] <= 150.1 and lows[1] >= -15.1 and highs[1] <= 35.1


# -- the servos -----------------------------------------------------------------------------------


def test_nothing_jumps_at_power_on(rig):
    neck, pan, tilt = rig
    pan.position = d.MIDDLE + 70 * d.COUNTS_PER_DEGREE
    pan.set(d.PRESENT_POSITION, round(pan.position))
    neck.prepare()
    assert abs(neck.angle(1, pan.get(d.GOAL_POSITION)) - 70) < 0.2 and pan.get(d.TORQUE_ENABLE) == 1
    assert pan.get(d.OPERATING_MODE) == d.CURRENT_BASED_POSITION and pan.get(d.GOAL_CURRENT) == 300
    assert pan.get(d.CURRENT_LIMIT) == 300 and tilt.get(d.CURRENT_LIMIT) == 600
    assert pan.get(d.BUS_WATCHDOG) == 25
    kept = pan.kept
    neck.prepare()
    assert pan.kept == kept  # lasting memory is written once


@pytest.mark.parametrize("sign", [1, -1])
def test_a_power_cut_cannot_make_it_turn_the_long_way_round(rig, sign):
    """The head was left at 140 degrees. After the cut its servo reads a whole turn less, or more."""
    neck, pan, tilt = rig
    left_at = d.MIDDLE + sign * 140 * d.COUNTS_PER_DEGREE
    pan.position = left_at - sign * d.COUNTS_PER_TURN
    pan.set(d.PRESENT_POSITION, round(pan.position))
    neck.prepare()
    furthest = 0.0

    def watch(now):
        nonlocal furthest
        furthest = max(furthest, abs(pan.position - (left_at - sign * d.COUNTS_PER_TURN)) / d.COUNTS_PER_DEGREE)

    run(neck, (pan, tilt), 4, each=watch)
    assert abs(furthest - 140) < 2  # the short way: 140 degrees back to the front, not 220 onward
    assert abs(neck.where()[0]) < 1 and not neck.trouble


def test_a_head_that_is_wound_up_stays_limp(rig):
    neck, pan, _ = rig
    pan.set(d.PRESENT_POSITION, round(d.MIDDLE + 171 * d.COUNTS_PER_DEGREE))
    with pytest.raises(d.ServoError, match="forward by hand"):
        neck.prepare()
    assert pan.get(d.TORQUE_ENABLE) == 0


def test_a_hand_wins_and_it_carries_on_from_there(rig):
    neck, pan, tilt = rig
    neck.prepare()
    now = run(neck, [pan, tilt], 0.5)
    pan.held = True
    neck.look(80, 0)
    now = run(neck, [pan, tilt], 2.5, now)
    assert pan.get(d.TORQUE_ENABLE) == 0  # it let go
    pan.held, pan.position = False, d.MIDDLE - 30 * d.COUNTS_PER_DEGREE
    pan.set(d.PRESENT_POSITION, round(pan.position))
    seen = []
    neck.look(0, 0)
    now = run(neck, [pan, tilt], 6, now, lambda _: seen.append(neck.angle(1, pan.position)))
    assert pan.get(d.TORQUE_ENABLE) == 1 and abs(seen[-1]) < 1
    assert max(abs(a - b) for a, b in zip(seen, seen[1:], strict=False)) < 4  # no jerk when it takes hold again


def test_heat_and_faults_are_said_once(rig):
    neck, pan, tilt = rig
    said = []
    neck._on_trouble = said.append
    neck.prepare()
    pan.set(d.PRESENT_TEMPERATURE, 63)
    now = run(neck, [pan, tilt], 1)
    assert len(said) == 1 and "warm" in said[0] and pan.get(d.TORQUE_ENABLE) == 0
    pan.set(d.PRESENT_TEMPERATURE, 40)
    pan.set(d.HARDWARE_ERROR, 0x20)
    run(neck, [pan, tilt], 1, now + 301)
    assert "overloaded" in said[-1]


# -- a pretend room -------------------------------------------------------------------------------


class Room:
    """People who move and talk, a camera that is late and noisy, and microphones that wobble."""

    def __init__(self, seed=1, limit=150, delay=0.16, fps=12, fov=66):
        self.rng = random.Random(seed)
        self.delay, self.fps, self.fov = delay, fps, fov
        cfg = Robot()
        self.pan, self.tilt = Servo(1), Servo(2)
        self.neck = Neck(cfg.neck, d.Bus(PretendWire(self.pan, self.tilt), echo=True))
        self.gazes = []
        self.body = Body(cfg, self.neck, mics=self, on_gaze=lambda *g: self.gazes.append(g))
        self.neck.prepare()
        self.now, self.log, self.people, self.talking = 100.0, [], {}, None
        self._frame, self._waiting = 0.0, []

    @property
    def head(self):
        return self.neck.angle(1, self.pan.position)

    def direction(self):
        if self.talking is None:
            return 0, False
        return round(self.people[self.talking](self.now) + self.rng.gauss(0, 6)) % 360, True

    def run(self, seconds):
        for _ in range(round(seconds * HZ)):
            self.now += 1 / HZ
            if self.now >= self._frame:
                self._frame = self.now + 1 / self.fps
                self._waiting.append((self.now, self._snap()))
            while self._waiting and self.now - self._waiting[0][0] >= self.delay:
                taken, raw = self._waiting.pop(0)
                pan, tilt = self.neck.where(taken)
                self.body.saw([Face(pan + left, tilt + up, size) for left, up, size in raw], taken)
            self.body.tick(1 / HZ, self.now)
            self.pan.move(1 / HZ)
            self.tilt.move(1 / HZ)
            self.log.append((self.now, self.head))

    def _snap(self):
        """What the camera sees at this instant, relative to where the real head points."""
        seen = []
        tilt = self.neck.angle(1, self.tilt.position)
        for place in self.people.values():
            left = wrap(place(self.now) - self.head)
            if abs(left) < self.fov / 2 and self.rng.random() > 0.05:  # one face in twenty is missed
                seen.append((left + self.rng.gauss(0, 0.6), 8 - tilt + self.rng.gauss(0, 0.6), 0.2))
        return seen


def test_it_finds_a_voice_it_cannot_see_and_then_holds_still():
    room = Room()
    room.people["Sam"] = lambda now: 110.0
    room.run(1)
    room.talking = "Sam"
    began = room.now
    room.run(6)
    there = next(t for t, head in room.log if t > began and abs(head - 110) < 8) - began
    assert there < 2.6
    still = [head for t, head in room.log if t > began + 4]
    assert np.std(still) < 0.5 and abs(np.mean(still) - 110) < 6
    assert max(head for _, head in room.log) < 110 + 9  # noisy ears may overshoot by a little, never by a lot


def test_it_follows_somebody_walking():
    room = Room()
    room.people["Sam"] = lambda now: -60 + 25 * max(0.0, min(5.0, now - 103))  # 25 degrees a second
    room.body.neck.look(-60, 5)
    room.talking = "Sam"
    room.run(10)
    walking = [abs(head - (-60 + 25 * (t - 103))) for t, head in room.log if 104 < t < 108]
    assert np.percentile(walking, 95) < 15  # always well inside the camera's picture
    speeds = np.abs(np.diff([h for t, h in room.log if t > 101])) * HZ
    assert max(speeds) < 150


def test_a_swaying_face_moves_the_eyes_and_not_the_head():
    room = Room()
    room.people["Sam"] = lambda now: 3 * math.sin(now * 1.5)
    room.run(12)
    calm = [head for t, head in room.log if t > 104]
    assert max(calm) - min(calm) < 5
    assert max(abs(g[0]) for g in room.gazes[50:]) > 0.08


def test_it_turns_to_whoever_speaks_without_flickering():
    room = Room(seed=5)
    room.people = {"Sam": lambda now: 25.0, "Ana": lambda now: -25.0}
    room.talking = "Sam"
    room.run(4)
    assert room.head > 12
    room.talking = "Ana"
    began = room.now
    room.run(5)
    turned = next(t for t, head in room.log if t > began and head < -12) - began
    assert 0.2 < turned < 3
    assert all(head < -10 for t, head in room.log if t > began + 3.2)


def test_somebody_walking_round_the_back_does_not_make_it_swing():
    room = Room()
    room.people["Sam"] = lambda now: wrap(100 + 20 * max(0.0, min(6.0, now - 104)))  # 100 degrees to 220 = -140
    room.talking = "Sam"
    room.run(8)
    assert all(head > 60 for t, head in room.log if 104 < t < 107.4)
    room.run(6)
    assert room.head < -100  # once they are out from behind, it goes to find them


def test_one_bang_is_not_a_voice():
    a = Attention()
    a.heard(120, True, 1.0)
    a.heard(0, False, 1.1)
    assert a.choose(1.2) is None


# -- lights, microphones --------------------------------------------------------------------------


def test_light_signal():
    raw = lights.encode([(0, 1, 0)], 1.0)
    bits = "".join(f"{b:08b}" for b in raw[:9])
    assert bits[:24] == "110" * 8 and bits[24:] == "100" * 16 and len(raw) == 9 + 90
    for mode in ("idle", "listening", "thinking", "speaking", "private", "sleeping"):
        for french in (True, False):
            ring = lights.picture(mode, 12.3, 70, french=french, direction=90, level=0.5)
            assert len(ring) == 70 and all(0 <= part <= 1.35 for light in ring for part in light)


def test_the_ring_points_at_the_voice():
    ring = lights.picture("listening", 0, 70, direction=90)
    assert max(range(70), key=lambda i: ring[i][2]) in (17, 18)


def test_the_ring_can_be_glued_either_way_round():
    sent = []

    class Port:
        write = staticmethod(sent.append)

    # Green belongs at the nose and red a quarter turn to the robot's left. Light 1 of the strip sits at the nose.
    colours = [(0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    for direction in (1, -1):
        lights.GlowRing(Ring(leds=4, front=1, direction=direction, brightness=0.4), Port).show(colours)
    on = lights._BITS[round(255 * 0.4)]
    where = [([raw[i * 9:i * 9 + 3] for i in range(4)].index(on), [raw[i * 9 + 3:i * 9 + 6] for i in range(4)].index(on))
             for raw in sent]
    assert where == [(1, 2), (1, 0)]


def test_the_microphone_boards_answers():
    class Device:
        answers = [bytes([64, 0, 0, 0, 0]), bytes([0, 0x5E, 0x01, 1, 0])]

        def ctrl_transfer(self, *_):
            return self.answers.pop(0)

    assert MicBoard(Device()).direction() == (350, True)
