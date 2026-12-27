"""Signed permission slips: nothing is sent, shared, ordered or changed elsewhere without one.

The private key lives on the robot, next to the person. The hub, which runs the language model and reads mail and
web pages, never has it. Each tool server holds only the public key. So the steps are:

  1. A tool server is asked to do something that leaves the house. It answers "approval required" with the exact
     payload it would act on.
  2. The robot shows that payload in its own words. A finger on the screen (or, for the scopes that allow it, a
     clear spoken yes) makes the robot sign a slip for exactly that payload.
  3. The hub passes the slip along. The server checks the signature, its own name, the scope, the payload's
     fingerprint, the time and that the slip was never used. Only then does it act.

If the payload changes by one letter, the slip is worthless. If the hub is taken over, it still can't make one.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

LIFETIME = 90  # seconds between the yes and the action
SKEW = 30  # how far apart the two clocks may be


class NotApproved(Exception):
    """The slip was missing, wrong, late or used before."""


@dataclass(frozen=True)
class Scope:
    title: str
    yes: str
    voice: bool  # may a spoken yes approve it, or does it need a finger?


# Every scope that exists. A server can't invent one, and the robot refuses scopes it doesn't know.
SCOPES: dict[str, Scope] = {
    "mail.send": Scope("Send this email?", "Send", voice=True),
    "message.send": Scope("Send this message?", "Send", voice=True),
    "calendar.invite": Scope("Send this invitation?", "Send", voice=True),
    "calendar.change": Scope("Change this for everyone?", "Change it", voice=True),
    "calendar.delete": Scope("Delete this event?", "Delete", voice=True),
    "shop.checkout": Scope("Hand this order to your phone?", "Approve", voice=False),
    "agent.write": Scope("Let this agent change files?", "Allow", voice=False),
    "tool.use": Scope("Use this tool?", "Allow", voice=False),
}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def canonical(value: Any) -> bytes:
    """One way to write each payload, so both ends get the same fingerprint."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def fingerprint(audience: str, scope: str, payload: dict[str, Any]) -> str:
    return _b64(hashlib.sha256(canonical([audience, scope, payload])).digest())


class Signer:
    """The robot's half."""

    def __init__(self, key: Ed25519PrivateKey, device: str = "buddy") -> None:
        self._key, self._device = key, device

    @classmethod
    def load(cls, path: Path, device: str = "buddy") -> Signer:
        """Reads the key, making it on the first run. The file is readable only by this account."""
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = Ed25519PrivateKey.generate().private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
        key = serialization.load_pem_private_key(path.read_bytes(), None)
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError(f"{path} is not an Ed25519 key")
        return cls(key, device)

    @property
    def public(self) -> str:
        return _b64(self._key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))

    def sign(self, audience: str, scope: str, payload: dict[str, Any], via: str) -> str:
        if scope not in SCOPES:
            raise NotApproved(f"unknown scope {scope}")
        if via not in ("touch", "voice") or (via == "voice" and not SCOPES[scope].voice):
            raise NotApproved(f"{scope} needs a finger on the screen")
        now = int(time.time())
        claims = canonical({"v": 1, "aud": audience, "scope": scope, "fp": fingerprint(audience, scope, payload),
                            "id": secrets.token_hex(12), "iat": now, "exp": now + LIFETIME, "via": via,
                            "dev": self._device})
        return f"{_b64(claims)}.{_b64(self._key.sign(claims))}"


class Used:
    """Remembers used slips, on disk when a path is given so a restart doesn't forget."""

    def __init__(self, path: Path | str = ":memory:") -> None:
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._db.execute("CREATE TABLE IF NOT EXISTS used (id TEXT PRIMARY KEY, exp INTEGER NOT NULL)")
        self._lock = threading.Lock()

    def claim(self, id_: str, exp: int, now: float) -> bool:
        with self._lock:
            self._db.execute("DELETE FROM used WHERE exp < ?", (int(now) - 3600,))
            return self._db.execute("INSERT OR IGNORE INTO used VALUES (?,?)", (id_, exp)).rowcount == 1

    def close(self) -> None:
        self._db.close()


class Checker:
    """A tool server's half. It knows its own name and the robot's public key, and nothing else."""

    def __init__(self, audience: str, public: str, used: Used | None = None) -> None:
        self.audience = audience
        self._key = Ed25519PublicKey.from_public_bytes(_unb64(public)) if public else None
        self._used = used or Used()

    def check(self, token: str, scope: str, payload: dict[str, Any], now: float | None = None) -> dict[str, Any]:
        """Returns the claims, or raises NotApproved. A slip works once."""
        now = time.time() if now is None else now
        if self._key is None:
            raise NotApproved("this server doesn't know the robot's key yet")
        try:
            body, signature = (_unb64(part) for part in token.split("."))
            self._key.verify(signature, body)
            claims = json.loads(body)
        except (ValueError, InvalidSignature):
            raise NotApproved("the slip isn't signed by the robot") from None
        if claims.get("v") != 1 or claims["aud"] != self.audience or claims["scope"] != scope:
            raise NotApproved("the slip is for something else")
        if claims["fp"] != fingerprint(self.audience, scope, payload):
            raise NotApproved("what was approved is not what would be done")
        if not claims["iat"] - SKEW <= now <= claims["exp"] + SKEW:
            raise NotApproved("the slip has expired")
        if claims["via"] == "voice" and not SCOPES[scope].voice:
            raise NotApproved("this needs a finger on the screen")
        if not self._used.claim(claims["id"], claims["exp"], now):
            raise NotApproved("the slip was already used")
        return dict(claims)


def _money(value: Any) -> str:
    return f"${float(value):,.2f}"


def describe(audience: str, scope: str, payload: dict[str, Any]) -> tuple[list[tuple[str, str]], str]:
    """The lines and the text the robot shows. Everything in the payload appears somewhere; nothing is hidden."""
    p = dict(payload)
    lines: list[tuple[str, str]] = []
    body = ""

    def take(label: str, key: str) -> None:
        value = p.pop(key, None)
        if value not in (None, "", []):
            lines.append((label, ", ".join(map(str, value)) if isinstance(value, list) else str(value)))

    if scope == "mail.send":
        for label, key in (("From", "from"), ("To", "to"), ("Cc", "cc"), ("Subject", "subject")):
            take(label, key)
        body = str(p.pop("text", ""))
    elif scope == "message.send":
        take("To", "to")
        body = str(p.pop("text", ""))
    elif scope.startswith("calendar."):
        for label, key in (("What", "title"), ("When", "when"), ("Where", "where"), ("Tells", "guests")):
            take(label, key)
        body = str(p.pop("notes", ""))
    elif scope == "shop.checkout":
        items = p.pop("items", [])
        for item in items:
            lines.append((f"{item['quantity']} ×", f"{item['title']}, up to {_money(item['limit'])} each"))
        lines.append(("Links to", ", ".join(sorted({urlsplit(i["link"]).hostname or i["link"] for i in items}))))
        lines.append(("At most", _money(p.pop("total"))))
        take("Shop", "shop")
    elif scope == "agent.write":
        take("Agent", "agent")
        take("Project", "project")
        body = str(p.pop("task", ""))
    elif scope == "tool.use":
        take("Server", "server")
        take("Tool", "tool")
        for key, value in (p.pop("args", None) or {}).items():
            lines.append((str(key), value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)))
    for key, value in p.items():  # anything this version doesn't know still gets shown
        lines.append((key, value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)))
    return lines, body
