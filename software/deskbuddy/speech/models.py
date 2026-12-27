"""The speech and vision models: where they come from, and fetching them once.

All of them run in the house, on the robot or on the hub. Sound is never sent to the internet.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import tarfile
import tempfile
from collections.abc import Iterator
from pathlib import Path

import httpx2 as httpx

log = logging.getLogger(__name__)

SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models"

KWS = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
PARAKEET = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
VOICES = "sherpa-onnx-supertonic-3-tts-int8-2026-05-11"
FACES = "face_detection_yunet_2023mar.onnx"
WHO = "face_recognition_sface_2021dec.onnx"

# name -> (address, SHA-256 of the file as downloaded on 25 December 2026)
SOURCES: dict[str, tuple[str, str]] = {
    "silero_vad.onnx": (
        f"{SHERPA}/asr-models/silero_vad.onnx",
        "9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6"),
    KWS: (
        f"{SHERPA}/kws-models/{KWS}.tar.bz2",
        "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a"),
    PARAKEET: (
        f"{SHERPA}/asr-models/{PARAKEET}.tar.bz2",
        "45894326b0394a80b928be7f80dad937e94275acd0ebbd8de356c95f4d539f9d"),
    VOICES: (
        f"{SHERPA}/tts-models/{VOICES}.tar.bz2",
        "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427"),
    FACES: (
        f"{ZOO}/face_detection_yunet/{FACES}",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    WHO: (
        f"{ZOO}/face_recognition_sface/{WHO}",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
}


ROBOT = ["silero_vad.onnx", KWS, PARAKEET, VOICES, FACES]
HUB = [PARAKEET, VOICES]


def _safe_members(tar: tarfile.TarFile) -> Iterator[tarfile.TarInfo]:
    for member in tar.getmembers():
        if member.isfile() or member.isdir():
            yield member


def fetch(name: str, folder: Path) -> Path:
    """Download a model unless it is already there. A wrong checksum stops the install."""
    target = folder / name
    if target.exists():
        return target
    url, expected = SOURCES[name]
    folder.mkdir(parents=True, exist_ok=True)
    log.info("downloading %s", name)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        part = Path(work) / "download"
        digest = hashlib.sha256()
        with httpx.stream("GET", url, follow_redirects=True, timeout=120) as response, part.open("wb") as f:
            response.raise_for_status()
            for chunk in response.iter_bytes(1 << 20):
                digest.update(chunk)
                f.write(chunk)
        if digest.hexdigest() != expected:
            raise RuntimeError(f"{name} did not match its checksum, so it was thrown away. "
                               f"The file at {url} may have been replaced.")
        if url.endswith(".tar.bz2"):
            out = Path(work) / "out"
            with tarfile.open(part) as tar:
                tar.extractall(out, members=_safe_members(tar), filter="data")
            shutil.move(str(out / name), str(target))
        else:
            shutil.move(str(part), str(target))
    return target
