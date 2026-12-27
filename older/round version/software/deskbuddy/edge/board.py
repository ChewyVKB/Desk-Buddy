"""The two plain wires: the privacy switch's sense line, and the little buzzer that works without the speaker.

The switch itself is not software. It cuts the power to the microphones and the camera. This only notices.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..config import Pins

log = logging.getLogger(__name__)


class Board:
    def __init__(self, cfg: Pins, on_privacy: Callable[[bool], None]) -> None:
        from gpiozero import Button, PWMOutputDevice  # type: ignore[import-not-found,unused-ignore]

        # The line is high while privacy is on: it is the red light's own supply, through a divider.
        self._sense: Any = Button(cfg.privacy, pull_up=None, active_state=True, bounce_time=0.05)
        self._sense.when_pressed = lambda: on_privacy(True)
        self._sense.when_released = lambda: on_privacy(False)
        self._buzzer: Any = PWMOutputDevice(cfg.buzzer, frequency=880)

    @property
    def private(self) -> bool:
        return bool(self._sense.is_pressed)

    def chime(self) -> None:
        for tone in (880, 1175, 1480):
            self._buzzer.frequency, self._buzzer.value = tone, 0.4
            time.sleep(0.11)
        self._buzzer.off()

    def close(self) -> None:
        self._buzzer.off()
        self._sense.close()
        self._buzzer.close()


class Backlight:
    """The screen's lamp. It fades instead of jumping."""

    def __init__(self, folder: Path) -> None:
        self._file = folder / "brightness"
        self._most = int((folder / "max_brightness").read_text())
        self._now = int(self._file.read_text()) / self._most

    @classmethod
    def find(cls, root: Path = Path("/sys/class/backlight")) -> Backlight | None:
        for folder in sorted(root.glob("*")) if root.exists() else []:
            return cls(folder)
        return None

    def towards(self, wanted: float) -> None:
        if abs(wanted - self._now) < 0.004:
            return
        # Wakes at once, goes dark over a few seconds.
        self._now = wanted if wanted > self._now else max(wanted, self._now - 0.12)
        self._file.write_text(str(round(self._now * self._most)))
