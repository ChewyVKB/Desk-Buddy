"""Introducing the robot and the hub to each other, once, by hand.

The robot shows its public signing key. The hub answers with one line that holds its address, its certificate and the
key to its door. From then on each trusts exactly the other: no password travels and no cloud is involved.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

from .approval import Checker, Signer
from .config import Config, data_dir, keep, link_keys


def on_the_robot(cfg: Config, say: Any = print, ask: Any = input) -> None:
    signer = Signer.load(data_dir() / "robot.key", cfg.robot.name)
    say(f"1. On the hub, run:\n\n   deskbuddy pair {signer.public}\n")
    accept(ask("2. Paste the line it prints here: ").strip())
    say("Paired. Start the robot with: deskbuddy robot")


def accept(line: str) -> None:
    try:
        got = json.loads(base64.urlsafe_b64decode(line))
        url, key, certificate = str(got["url"]), str(got["key"]), str(got["certificate"])
        if not url.startswith("https://") or "BEGIN CERTIFICATE" not in certificate:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise SystemExit("That isn't the line from the hub. Copy all of it, from the first letter to the last.") from None
    folder = data_dir()
    path = folder / "hub.crt"
    path.write_text(certificate, encoding="utf-8")
    keys = {**link_keys(), "robot": key}
    fd = os.open(folder / "keys.env", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.writelines(f"{k}={v}\n" for k, v in keys.items())
    keep(hub={"url": url, "certificate": str(path)})


def on_the_hub(cfg: Config, public_key: str) -> str:
    """Returns the line for the robot. It holds a key, so it is shown once and not stored."""
    from .hub.server import certificate

    try:
        Checker("test", public_key)
    except ValueError:
        raise SystemExit("That isn't a robot's key.") from None
    folder = data_dir()
    (folder / "robot.pub").write_text(public_key, encoding="utf-8")
    cert, _ = certificate(folder / "tls", cfg.hub.names)
    line = {"url": f"https://{cfg.hub.names[0]}:{cfg.hub.port}", "key": link_keys()["robot"],
            "certificate": cert.read_text(encoding="utf-8")}
    return base64.urlsafe_b64encode(json.dumps(line).encode()).decode()


def robot_key(folder: Path | None = None) -> str:
    path = (folder or data_dir()) / "robot.pub"
    given = os.environ.get("ROBOT_KEY", "").strip()
    if given:
        return given
    if not path.exists():
        raise SystemExit("No robot is paired with this hub yet. On the robot, run: deskbuddy pair")
    return path.read_text(encoding="utf-8").strip()
