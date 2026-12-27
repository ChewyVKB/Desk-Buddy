"""Speaks every line in ../lines.js with the robot's own voice, and notes how loud each moment is so the mouth can move.

Usage: python voice.py <folder with the speech models> [names...]      Needs Node, to read lines.js.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE.parent / "software"))
from deskbuddy.config import Speech  # noqa: E402
from deskbuddy.speech.speak import Voices  # noqa: E402
from deskbuddy.speech_text import Phrase  # noqa: E402

STEP = 0.04  # seconds between two mouth positions
NARRATOR = 2  # the video has a voice of its own


def main() -> None:
    models, only = Path(sys.argv[1]), sys.argv[2:]
    read = "globalThis.window=globalThis;require(process.argv[1]);console.log(JSON.stringify(Buddy.LINES))"
    lines = json.loads(subprocess.run(["node", "-e", read, str(HERE / "lines.js")], capture_output=True, check=True,
                                      encoding="utf-8").stdout)
    out = HERE / "voice"
    out.mkdir(exist_ok=True)
    table = HERE / "voice.js"
    known = json.loads(table.read_text("utf-8").split("=", 1)[1].rstrip(";\n")) if table.exists() else {}
    voices = {"": Voices(models, Speech(threads=4)), "tides": Voices(models, Speech(threads=4, speaker=NARRATOR, speed=0.98))}
    for name, phrases in lines.items():
        if only and name not in only:
            continue
        parts: list[np.ndarray] = []
        rate = 0
        for lang, text in phrases:
            sound, rate = voices.get(name, voices[""]).make(Phrase(text.replace("’", "'"), lang))
            parts += [sound, np.zeros(int(rate * 0.12), np.float32)]
        sound = np.concatenate(parts[:-1])
        sound = sound / max(0.05, float(np.abs(sound).max())) * 0.8
        sf.write(out / f"{name}.mp3", sound, rate, format="MP3", subtype="MPEG_LAYER_III", bitrate_mode="VARIABLE",
                 compression_level=0.55)
        size = int(rate * STEP)
        loud = [float(np.sqrt(np.mean(sound[i:i + size] ** 2))) for i in range(0, len(sound), size)]
        top = max(loud) or 1
        known[name] = [round(len(sound) / rate, 2), "".join("0123456789"[min(9, int(v / top * 9.99))] for v in loud)]
    known = {k: known[k] for k in lines if k in known}
    table.write_text("window.VOICE=" + json.dumps(known, separators=(",", ":")) + ";\n", "utf-8")
    total = sum(p.stat().st_size for p in out.glob("*.mp3"))
    print(len(known), "lines,", round(total / 1e6, 2), "MB,", round(sum(v[0] for v in known.values())), "seconds")


if __name__ == "__main__":
    main()
