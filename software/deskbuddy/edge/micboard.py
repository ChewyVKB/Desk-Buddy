"""The reSpeaker XVF3800 microphone board: where a voice is coming from.

The message format follows Seeed's own `xvf_host.py`: every value is a vendor control transfer over USB.
"""

from __future__ import annotations

import logging
import struct
import time
from typing import Any

log = logging.getLogger(__name__)

VENDOR, PRODUCT = 0x2886, 0x001A
OUT, IN = 0x40, 0xC0  # vendor request, device recipient
RETRY = 64
DOA_VALUE = (20, 18, "<HH")
VERSION = (48, 0, "<BBB")


class MicBoard:
    def __init__(self, device: Any) -> None:
        self._dev = device

    @classmethod
    def find(cls) -> MicBoard | None:
        try:
            import usb.core

            device = usb.core.find(idVendor=VENDOR, idProduct=PRODUCT)
        except Exception as exc:
            log.warning("could not look for the microphone board: %s", exc)
            return None
        return cls(device) if device is not None else None

    def _read(self, what: tuple[int, int, str]) -> tuple[int, ...]:
        resource, command, layout = what
        size = struct.calcsize(layout)
        for _ in range(20):
            raw = bytes(self._dev.ctrl_transfer(IN, 0, 0x80 | command, resource, size + 1, 200))
            if raw[0] == 0:
                return struct.unpack(layout, raw[1:1 + size])
            if raw[0] != RETRY:
                raise OSError(f"the board refused command {command}: status {raw[0]}")
            time.sleep(0.005)
        raise TimeoutError("the microphone board stayed busy")

    def version(self) -> str:
        return ".".join(map(str, self._read(VERSION)))

    def direction(self) -> tuple[int, bool]:
        """(degrees 0-359 around the board, is somebody speaking)"""
        degrees, speech = self._read(DOA_VALUE)
        return degrees % 360, bool(speech)
