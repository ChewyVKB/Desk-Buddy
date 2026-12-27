"""The room the simulator pretends to be in: one face, and the privacy switch."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from .attention import Face
from .robot import Robot


class Room:
    def __init__(self, robot: Robot) -> None:
        self._robot = robot

    def touched(self, m: dict[str, Any]) -> None:
        if m.get("do") == "private":
            self._robot.set_private(m.get("on") is True)
        elif m.get("do") == "face" and not self._robot.private:
            self._robot.body.saw([Face(float(m["pan"]), float(m["tilt"]), 0.25)], time.monotonic())

    async def show_pose(self) -> None:
        last = (999.0, 999.0)
        while True:
            await asyncio.sleep(1 / 30)
            pan, tilt = self._robot.body.neck.where()
            if abs(pan - last[0]) + abs(tilt - last[1]) > 0.05:
                last = pan, tilt
                self._robot.show({"t": "pose", "pan": round(pan, 2), "tilt": round(tilt, 2)})
