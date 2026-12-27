"""The camera: finding faces, recognising the ones you asked it to, and taking a photo when told.

Pictures are looked at in memory and thrown away. Nothing is recorded and nothing is sent, except the one photo you
ask for. When the privacy switch is on the camera has no power at all; this code then just waits for it to return.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from ..config import Eyes
from ..speech.models import FACES, WHO
from .attention import Face, pixel_to_angles

log = logging.getLogger(__name__)
SMALL = 640  # pixels wide, for finding faces
SAME_PERSON = 0.363  # OpenCV's published threshold for SFace with cosine similarity


class Camera(Protocol):
    def frame(self) -> np.ndarray | None: ...
    def close(self) -> None: ...


class Webcam:
    """Any USB camera: the XIAO in the robot's head, or a laptop's own."""

    def __init__(self, name: str) -> None:
        import cv2

        self._cap = cv2.VideoCapture(int(name) if name.isdigit() else name)
        if not self._cap.isOpened():
            raise RuntimeError(f"no camera at {name}")
        self._cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def frame(self) -> np.ndarray | None:
        ok, picture = self._cap.read()
        return picture if ok else None

    def close(self) -> None:
        self._cap.release()


class FaceFinder:
    def __init__(self, folder: Path, recognise: bool) -> None:
        import cv2

        self._cv2 = cv2
        self._find = cv2.FaceDetectorYN.create(str(folder / FACES), "", (SMALL, 360), 0.7, 0.3, 50)
        self._who = cv2.FaceRecognizerSF.create(str(folder / WHO), "") if recognise else None
        self.known: list[tuple[str, np.ndarray]] = []

    def find(self, picture: np.ndarray) -> np.ndarray:
        height, width = picture.shape[:2]
        self._find.setInputSize((width, height))
        _, found = self._find.detect(picture)
        return np.zeros((0, 15), np.float32) if found is None else np.asarray(found)

    def features(self, picture: np.ndarray, row: np.ndarray) -> np.ndarray:
        if self._who is None:
            raise RuntimeError("recognising people is switched off")
        return np.array(self._who.feature(self._who.alignCrop(picture, row)), dtype=np.float32)

    def name(self, picture: np.ndarray, row: np.ndarray) -> str:
        if self._who is None or not self.known:
            return ""
        mine = self.features(picture, row)
        score, name = max((float(self._who.match(mine, other, self._cv2.FaceRecognizerSF_FR_COSINE)), name)
                          for name, other in self.known)
        return name if score >= SAME_PERSON else ""


class Eyesight:
    """One thread that owns the camera."""

    def __init__(self, cfg: Eyes, open_camera: Callable[[], Camera], finder: FaceFinder,
                 where: Callable[[float | None], tuple[float, float]],
                 on_faces: Callable[[list[Face], float], None]) -> None:
        self._cfg, self._open, self.finder = cfg, open_camera, finder
        self._where, self._on_faces = where, on_faces
        self._latest: np.ndarray | None = None
        self._fresh = threading.Condition()
        self._running = False
        self.working = False
        self.private = False

    def start(self) -> None:
        self._running = True
        threading.Thread(target=self._loop, daemon=True, name="eyes").start()

    def stop(self) -> None:
        self._running = False

    def _loop(self) -> None:
        camera: Camera | None = None
        count = 0
        while self._running:
            if self.private:
                if camera:
                    camera.close()
                camera, self.working, self._latest = None, False, None
                time.sleep(0.3)
                continue
            began = time.monotonic()
            try:
                camera = camera or self._open()
                picture = camera.frame()
                if picture is None:
                    raise RuntimeError("no picture")
                with self._fresh:
                    self._latest = picture
                    self._fresh.notify_all()
                self.working = True
                self._on_faces(self.look(picture, began, count % 8 == 0), began)
                count += 1
            except Exception as exc:
                if self.working:
                    log.warning("the camera stopped: %s", exc)
                self.working = False
                if camera:
                    camera.close()
                camera = None
                time.sleep(2)
            time.sleep(max(0.005, 1 / self._cfg.fps - (time.monotonic() - began)))
        if camera:
            camera.close()

    def look(self, picture: np.ndarray, taken: float, name_them: bool = False) -> list[Face]:
        import cv2

        height, width = picture.shape[:2]
        if width > SMALL:
            picture = cv2.resize(picture, (SMALL, round(height * SMALL / width)), interpolation=cv2.INTER_AREA)
            height, width = picture.shape[:2]
        head_pan, head_tilt = self._where(taken)
        faces = []
        for row in self.finder.find(picture):
            x, y, w, h = (float(v) for v in row[:4])
            left, up = pixel_to_angles(x + w / 2, y + h * 0.45, width, height, self._cfg.horizontal_fov,
                                       self._cfg.vertical_fov)
            faces.append(Face(head_pan + left, head_tilt + up, h / height,
                              self.finder.name(picture, row) if name_them else ""))
        return faces

    def next_frame(self, wait: float = 3.0) -> np.ndarray:
        with self._fresh:
            if not self._fresh.wait(wait) or self._latest is None:
                raise RuntimeError("The camera isn't answering.")
            return self._latest

    def photo(self, largest: int = 1600, quality: int = 88) -> bytes:
        return jpeg(self.next_frame(), largest, quality)

    def learn(self, count: int = 5, seconds: float = 8) -> list[np.ndarray]:
        """Collect a few views of the one face in front of the camera."""
        views: list[Any] = []
        end = time.monotonic() + seconds
        while len(views) < count and time.monotonic() < end:
            picture = self.next_frame()
            rows = self.finder.find(picture)
            if len(rows) == 1 and rows[0][3] > 0.12 * picture.shape[0]:
                views.append(self.finder.features(picture, rows[0]))
            time.sleep(0.4)
        return views


def jpeg(picture: np.ndarray, largest: int, quality: int) -> bytes:
    import cv2

    height, width = picture.shape[:2]
    scale = min(1.0, largest / max(height, width))
    if scale < 1:
        picture = cv2.resize(picture, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("the picture could not be packed")
    return bytes(data.tobytes())
