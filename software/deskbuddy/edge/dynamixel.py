"""The two neck servos, ROBOTIS XL330-M288-T, over DYNAMIXEL Protocol 2.0.

Addresses and units are from ROBOTIS's control table for this model. Only what the neck needs is here, so there is no
need for the vendor's SDK.
"""

from __future__ import annotations

import logging
import struct
import time
from typing import Any, Protocol

log = logging.getLogger(__name__)

HEADER = b"\xff\xff\xfd\x00"
PING, READ, WRITE, SYNC_WRITE, STATUS = 0x01, 0x02, 0x03, 0x83, 0x55
EVERYONE = 0xFE
MODEL = 1200  # XL330-M288
COUNTS_PER_TURN = 4096
COUNTS_PER_DEGREE = COUNTS_PER_TURN / 360
MIDDLE = 2048

# (address, bytes). Those below 64 are kept in the servo's memory and can change only while torque is off.
MODEL_NUMBER, ID, BAUD, RETURN_DELAY, OPERATING_MODE = (0, 2), (7, 1), (8, 1), (9, 1), (11, 1)
TEMPERATURE_LIMIT, CURRENT_LIMIT, MAX_POSITION, MIN_POSITION = (31, 1), (38, 2), (48, 4), (52, 4)
TORQUE_ENABLE, STATUS_LEVEL, HARDWARE_ERROR, BUS_WATCHDOG = (64, 1), (68, 1), (70, 1), (98, 1)
GOAL_CURRENT, PROFILE_ACCELERATION, PROFILE_VELOCITY, GOAL_POSITION = (102, 2), (108, 4), (112, 4), (116, 4)
PRESENT_CURRENT, PRESENT_POSITION, PRESENT_VOLTAGE, PRESENT_TEMPERATURE = (126, 2), (132, 4), (144, 2), (146, 1)

BAUDS = {57_600: 1, 115_200: 2, 1_000_000: 3, 2_000_000: 4}
CURRENT_BASED_POSITION = 5
PROBLEMS = {1: "result fail", 2: "bad instruction", 3: "bad checksum", 4: "out of range", 5: "wrong length",
            6: "over its limit", 7: "not allowed now"}
TROUBLES = {0x01: "its supply voltage is wrong", 0x04: "it is too hot", 0x10: "it has an electrical fault",
            0x20: "it is overloaded"}


class ServoError(Exception):
    """A servo didn't answer, or refused."""


class Wire(Protocol):
    def write(self, data: bytes) -> Any: ...
    def read(self, size: int) -> bytes: ...
    def reset_input_buffer(self) -> None: ...
    def close(self) -> None: ...


def _table() -> list[int]:
    out = []
    for i in range(256):
        c = i << 8
        for _ in range(8):
            c = (c << 1 ^ 0x8005) & 0xFFFF if c & 0x8000 else c << 1 & 0xFFFF
        out.append(c)
    return out


_CRC = _table()


def crc16(data: bytes) -> int:
    c = 0
    for byte in data:
        c = (c << 8 & 0xFFFF) ^ _CRC[(c >> 8 ^ byte) & 0xFF]
    return c


def packet(servo: int, instruction: int, params: bytes = b"") -> bytes:
    # The header's first three bytes may not appear inside, so an extra FD is put after them.
    body = (bytes([instruction]) + params).replace(b"\xff\xff\xfd", b"\xff\xff\xfd\xfd")
    head = HEADER + bytes([servo]) + struct.pack("<H", len(body) + 2)
    return head + body + struct.pack("<H", crc16(head + body))


def number(raw: bytes) -> int:
    return int.from_bytes(raw, "little", signed=len(raw) > 1)


class Bus:
    def __init__(self, wire: Wire, echo: bool) -> None:
        self._wire, self._echo = wire, echo

    @classmethod
    def open(cls, port: str, baud: int, echo: bool) -> Bus:
        import serial

        try:
            return cls(serial.Serial(port, baud, timeout=0.02, write_timeout=0.1, exclusive=None), echo)
        except (OSError, ValueError) as exc:
            raise ServoError(f"the port {port} can't be opened ({exc})") from exc

    def close(self) -> None:
        self._wire.close()

    def _send(self, data: bytes) -> None:
        self._wire.reset_input_buffer()
        self._wire.write(data)
        if self._echo:
            # On a one-wire bus the computer hears itself first.
            heard = self._exactly(len(data))
            if heard != data:
                raise ServoError("the bus is disturbed (what was sent did not come back)")

    def _exactly(self, size: int) -> bytes:
        got = b""
        end = time.monotonic() + 0.05
        while len(got) < size and time.monotonic() < end:
            got += self._wire.read(size - len(got))
        return got

    def _answer(self, servo: int) -> bytes:
        head = self._exactly(7)
        if len(head) < 7 or head[:4] != HEADER:
            raise ServoError(f"servo {servo} didn't answer")
        length = struct.unpack("<H", head[5:7])[0]
        rest = self._exactly(length)
        if len(rest) < length or struct.unpack("<H", rest[-2:])[0] != crc16(head + rest[:-2]):
            raise ServoError(f"servo {servo} answered with noise")
        body = rest[:-2].replace(b"\xff\xff\xfd\xfd", b"\xff\xff\xfd")
        if head[4] != servo or body[0] != STATUS:
            raise ServoError(f"servo {servo} didn't answer")
        # The top bit only says "I have a hardware problem"; that is read separately.
        if body[1] & 0x7F:
            raise ServoError(f"servo {servo} refused: {PROBLEMS.get(body[1] & 0x7F, body[1])}")
        return body[2:]

    def ping(self, servo: int) -> int | None:
        """The model number, or None when nobody answers."""
        try:
            self._send(packet(servo, PING))
            return number(self._answer(servo)[:2])
        except ServoError:
            return None

    def read(self, servo: int, what: tuple[int, int]) -> int:
        address, size = what
        self._send(packet(servo, READ, struct.pack("<HH", address, size)))
        raw = self._answer(servo)
        if len(raw) != size:
            raise ServoError(f"servo {servo} sent the wrong amount")
        return number(raw)

    def write(self, servo: int, what: tuple[int, int], value: int) -> None:
        address, size = what
        raw = (value & (1 << 8 * size) - 1).to_bytes(size, "little")
        self._send(packet(servo, WRITE, struct.pack("<H", address) + raw))
        if servo != EVERYONE:
            self._answer(servo)

    def keep(self, servo: int, what: tuple[int, int], value: int) -> None:
        """Write a lasting setting, but only when it is different: that memory wears out."""
        if self.read(servo, what) != value:
            self.write(servo, what, value)

    def aim(self, goals: dict[int, int]) -> None:
        """Send every goal in one message, so both joints start together. Nobody answers this one."""
        address, size = GOAL_POSITION
        params = struct.pack("<HH", address, size) + b"".join(
            bytes([servo]) + struct.pack("<i", goal) for servo, goal in goals.items())
        self._send(packet(EVERYONE, SYNC_WRITE, params))

    def trouble(self, servo: int) -> str:
        bits = self.read(servo, HARDWARE_ERROR)
        return ", ".join(words for bit, words in TROUBLES.items() if bits & bit)
