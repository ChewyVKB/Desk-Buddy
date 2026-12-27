"""Everything that is remembered, in one SQLite file.

Rows that can be made on either machine (cards, reviews, reminders, list items) have ids that never clash, so the
robot can work alone and the two copies can be merged later in any order.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cards (
  id TEXT PRIMARY KEY, deck TEXT NOT NULL COLLATE NOCASE, front TEXT NOT NULL, back TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '', front_lang TEXT NOT NULL DEFAULT 'en', back_lang TEXT NOT NULL DEFAULT 'en',
  added TEXT NOT NULL, fsrs TEXT, due TEXT, reps INTEGER NOT NULL DEFAULT 0, lapses INTEGER NOT NULL DEFAULT 0,
  first_seen TEXT);
CREATE INDEX IF NOT EXISTS cards_due ON cards(due);
CREATE INDEX IF NOT EXISTS cards_deck ON cards(deck);
CREATE TABLE IF NOT EXISTS reviews (
  id TEXT PRIMARY KEY, card TEXT NOT NULL, rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4), at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS reviews_card ON reviews(card, at);
CREATE TABLE IF NOT EXISTS reminders (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, text TEXT NOT NULL, due TEXT NOT NULL, repeat TEXT NOT NULL DEFAULT '',
  done INTEGER NOT NULL DEFAULT 0, changed TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, list TEXT NOT NULL COLLATE NOCASE, text TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
  changed TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assignments (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, course TEXT NOT NULL DEFAULT '', due TEXT,
  notes TEXT NOT NULL DEFAULT '', done INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS spend (day TEXT PRIMARY KEY, usd REAL NOT NULL, turns INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, tool TEXT NOT NULL, outcome TEXT NOT NULL, detail TEXT NOT NULL);
"""


def now_utc() -> datetime:
    return datetime.now(UTC)


def iso(when: datetime) -> str:
    """UTC with a fixed width, so comparing text in SQL compares times."""
    if when.tzinfo is None:
        raise ValueError("a time without a zone is ambiguous")
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def from_iso(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)


def new_id() -> str:
    return uuid.uuid4().hex


class Store:
    def __init__(self, path: Path | str) -> None:
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)

    def all(self, sql: str, *args: Any) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, args).fetchall()]

    def one(self, sql: str, *args: Any) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(sql, args).fetchone()
            return dict(row) if row else None

    def run(self, sql: str, *args: Any) -> int:
        """Returns how many rows changed."""
        with self._lock:
            return self._db.execute(sql, args).rowcount

    def script(self, sql: str) -> None:
        with self._lock:
            self._db.executescript(sql)

    def get(self, key: str, default: Any = None) -> Any:
        row = self.one("SELECT value FROM kv WHERE key=?", key)
        return json.loads(row["value"]) if row else default

    def put(self, key: str, value: Any) -> None:
        self.run("INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 key, json.dumps(value))

    def note(self, tool: str, outcome: str, detail: str = "") -> None:
        """The audit log: every tool call and every approval, with no message bodies in it."""
        self.run("INSERT INTO audit(at,tool,outcome,detail) VALUES(?,?,?,?)", iso(now_utc()), tool, outcome,
                 detail[:300])

    def add_spend(self, day: str, usd: float) -> None:
        self.run("INSERT INTO spend(day,usd,turns) VALUES(?,?,1) "
                 "ON CONFLICT(day) DO UPDATE SET usd=usd+excluded.usd, turns=turns+1", day, usd)

    def spend(self, day: str) -> float:
        row = self.one("SELECT usd FROM spend WHERE day=?", day)
        return float(row["usd"]) if row else 0.0

    # -- keeping two copies in step ---------------------------------------------------------------

    def latest(self, table: str, rows: list[dict[str, Any]]) -> int:
        """Merge reminders or list items: the newer change of each row wins, whichever side made it."""
        columns = {"reminders": ("id", "kind", "text", "due", "repeat", "done", "changed"),
                   "items": ("id", "list", "text", "done", "changed")}[table]
        updates = ",".join(f"{c}=excluded.{c}" for c in columns[1:])
        marks = ",".join("?" * len(columns))
        return sum(self.run(
            f"INSERT INTO {table}({','.join(columns)}) VALUES({marks}) ON CONFLICT(id) DO UPDATE SET {updates} "
            f"WHERE excluded.changed > {table}.changed", *(r[c] for c in columns)) for r in rows)

    def close(self) -> None:
        with self._lock:
            self._db.close()
