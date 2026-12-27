"""The two plain wires: the privacy switch's sense line, and the little buzzer that works without the speaker.

The switch itself is not software. It cuts the power to the microphones and the camera. This only notices.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..config import Pins
from ..config import Screen as ScreenSettings

log = logging.getLogger(__name__)
# The little piezo disc is loudest near 4 kHz.
CHIME = (3500, 3900, 4200)


class Board:
    def __init__(self, cfg: Pins, on_privacy: Callable[[bool], None]) -> None:
        from gpiozero import Button, PWMOutputDevice  # type: ignore[import-not-found,unused-ignore]

        # The line is high while privacy is on: it is the red light's own supply, through a divider.
        self._sense: Any = Button(cfg.privacy, pull_up=None, active_state=True, bounce_time=0.05)
        self._sense.when_pressed = lambda: on_privacy(True)
        self._sense.when_released = lambda: on_privacy(False)
        self._buzzer: Any = PWMOutputDevice(cfg.buzzer, frequency=CHIME[0])

    @property
    def private(self) -> bool:
        return bool(self._sense.is_pressed)

    def chime(self) -> None:
        for tone in CHIME:
            self._buzzer.frequency, self._buzzer.value = tone, 0.5
            time.sleep(0.11)
        self._buzzer.off()

    def close(self) -> None:
        self._buzzer.off()
        self._sense.close()
        self._buzzer.close()


class Backlight:
    """The lamp of a screen that has one the computer can reach. It fades instead of jumping."""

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


def _switch_output(name: str, on: bool) -> None:
    where = {"WAYLAND_DISPLAY": "wayland-0", "XDG_RUNTIME_DIR": f"/run/user/{getattr(os, 'getuid', int)()}"} | os.environ
    try:
        subprocess.run(["wlr-randr", "--output", name, "--on" if on else "--off"], env=where, timeout=8, check=True,
                       capture_output=True)
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("The screen can't be switched %s: %s", "on" if on else "off", exc)


class Shade:
    """For the HDMI screen, whose lamp is out of reach: the page draws itself darker, and asleep the picture goes off."""

    def __init__(self, cfg: ScreenSettings, show: Callable[[dict[str, Any]], None],
                 switch: Callable[[str, bool], None] = _switch_output) -> None:
        self._cfg, self._show, self._switch = cfg, show, switch
        self._now, self._on = 1.0, True
        self._work = threading.Lock()

    @property
    def level(self) -> float:
        return self._now

    def towards(self, wanted: float) -> None:
        dark = wanted <= self._cfg.asleep and self._cfg.off_when_asleep
        # Wake first, then draw: a question must never wait behind a dark screen.
        if dark is self._on and (not dark or self._now <= wanted + 0.004):
            self._on = not dark
            threading.Thread(target=self._turn, args=(self._on,), daemon=True).start()
        if abs(wanted - self._now) < 0.004:
            return
        self._now = wanted if wanted > self._now else max(wanted, self._now - 0.12)
        self._show({"t": "light", "level": round(self._now, 3)})

    def _turn(self, on: bool) -> None:
        with self._work:
            if on is self._on:  # it may have changed its mind meanwhile
                self._switch(self._cfg.output, on)
