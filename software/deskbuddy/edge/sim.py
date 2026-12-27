"""The room the simulator pretends to be in: people with faces and voices, and the privacy switch."""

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
        elif m.get("do") == "room" and not self._robot.private:
            now, body = time.monotonic(), self._robot.body
            faces = m.get("faces", [])[:4]
            body.saw([Face(float(f["pan"]), float(f["tilt"]), float(f.get("size", 0.25))) for f in faces], now)
            body.heard(float(m.get("voice") or 0), m.get("voice") is not None, now)

    async def show_pose(self) -> None:
        last = (999.0, 999.0)
        while True:
            await asyncio.sleep(1 / 30)
            pan, tilt = self._robot.body.neck.where()
            if abs(pan - last[0]) + abs(tilt - last[1]) > 0.05:
                last = pan, tilt
                self._robot.show({"t": "pose", "pan": round(pan, 2), "tilt": round(tilt, 2)})
