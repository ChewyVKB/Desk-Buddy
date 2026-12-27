"""The glow ring in the base. It says at a glance what the robot is doing, and never more than a glow.

The strip is a WS2812B, whose one-wire signal is made with the SPI port: each bit becomes three SPI bits. That gives
exact timing without a kernel driver, and it works on the Raspberry Pi 5 family, where the older PWM trick doesn't.
"""

from __future__ import annotations

import math
import struct
from typing import Any

from ..config import Ring

Colour = tuple[float, float, float]
SPEED = 2_400_000  # three SPI bits make one 1.25 microsecond WS2812 bit
_BITS = {byte: int("".join("110" if byte >> i & 1 else "100" for i in range(7, -1, -1)), 2).to_bytes(3, "big")
         for byte in range(256)}
# From linux/spi/spidev.h: SPI_IOC_WR_MODE and SPI_IOC_WR_MAX_SPEED_HZ.
SET_MODE, SET_SPEED = 0x40016B01, 0x40046B04
LATCH = bytes(90)  # 300 microseconds of silence shows the colours

# The same light as the eyes on the screen has in each mood.
MOON, AQUA, VIOLET, PEACH = (0.66, 0.72, 1.0), (0.32, 0.95, 0.92), (0.62, 0.5, 1.0), (1.0, 0.66, 0.4)
RED, AMBER = (1.0, 0.08, 0.05), (1.0, 0.55, 0.1)
BLEU, BLANC, ROUGE = (0.05, 0.18, 1.0), (0.9, 0.9, 0.95), (1.0, 0.06, 0.08)


def encode(colours: list[Colour], brightness: float) -> bytes:
    out = bytearray()
    for red, green, blue in colours:
        for part in (green, red, blue):  # the strip wants green first
            level = max(0.0, min(1.0, part)) ** 2.2 * brightness * 255
            out += _BITS[round(level)]
    return bytes(out) + LATCH


def _spot(angle: float, centre: float, width: float) -> float:
    off = abs((angle - centre + 180) % 360 - 180)
    return max(0.0, math.cos(min(1.0, off / width) * math.pi / 2)) ** 2


def picture(mode: str, now: float, leds: int, *, french: bool = False, level: float = 0.0, direction: float = 0.0,
            alert: bool = False) -> list[Colour]:
    """The ring at one moment. Light 0 is at the front and angles grow to the robot's left."""
    breath = 0.5 - 0.5 * math.cos(now * math.tau / 5.2)
    out: list[Colour] = []
    for i in range(leds):
        angle = i * 360 / leds
        if alert:
            tone, glow = AMBER, 0.35 + 0.5 * breath
        elif mode == "private":
            tone, glow = RED, 0.45
        elif mode == "sleeping":
            tone, glow = MOON, 0.12 * breath
        elif mode == "listening":
            tone, glow = AQUA, 0.35 + 0.55 * _spot(angle, direction, 60) + 0.2 * level
        elif mode == "thinking":
            behind = (now * 260 - angle) % 360  # a soft comet that travels around
            tone, glow = VIOLET, 0.12 + 0.85 * max(0.0, 1 - behind / 150) ** 2
        elif mode == "speaking":
            tone, glow = PEACH, 0.4 + 0.5 * level
        else:
            tone, glow = MOON, 0.18 + 0.1 * breath
        if french and mode not in ("private", "sleeping") and not alert:
            # The flag, laid around the ring: blue on the left, white in front, red on the right.
            left = math.sin(math.radians(angle))
            tone = BLEU if left > 0.45 else ROUGE if left < -0.45 else BLANC
            glow = max(glow, 0.35)
        out.append((tone[0] * glow, tone[1] * glow, tone[2] * glow))
    return out


class GlowRing:
    def __init__(self, cfg: Ring, port: Any) -> None:
        self._cfg, self._port = cfg, port
        self._shown = b""

    @classmethod
    def open(cls, cfg: Ring) -> GlowRing:
        import fcntl

        port = open(cfg.spi, "wb", buffering=0)  # noqa: SIM115
        control = fcntl.ioctl  # type: ignore[attr-defined,unused-ignore]
        control(port, SET_MODE, struct.pack("B", 0))
        control(port, SET_SPEED, struct.pack("I", SPEED))
        return cls(cfg, port)

    def show(self, colours: list[Colour]) -> None:
        # Light `front` of the strip gets the colour meant for the nose, and the rest follow either way round.
        turned = [colours[self._cfg.direction * (i - self._cfg.front) % len(colours)] for i in range(len(colours))]
        data = encode(turned, self._cfg.brightness)
        if data != self._shown:
            self._shown = data
            self._port.write(data)

    def off(self) -> None:
        self.show([(0.0, 0.0, 0.0)] * self._cfg.leds)
