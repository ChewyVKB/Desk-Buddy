"""What the robot remembers, and finding it again.

Four layers, from quick to slow:
  * the conversation itself, which ends after twenty quiet minutes;
  * facts about you ("remember that..."), which every new conversation starts with;
  * notes and class documents, cut into pieces and searched when a question needs them;
  * study history, which lives with the cards.

Search joins two lists: exact words (SQLite's FTS5) and meaning (vectors from an embeddings server in the house). If
that server is away, words alone still work.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import httpx2 as httpx
import numpy as np
from pydantic import Field

from ..store import Store, iso, now_utc
from .toolbox import Result

if TYPE_CHECKING:
    from .app import Hub

log = logging.getLogger(__name__)
SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY, text TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pieces (
  id INTEGER PRIMARY KEY, source TEXT NOT NULL, part INTEGER NOT NULL, text TEXT NOT NULL, mark TEXT NOT NULL,
  vector BLOB, UNIQUE (source, part));
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(text, content='pieces', content_rowid='id',
  tokenize="unicode61 remove_diacritics 2");
CREATE TRIGGER IF NOT EXISTS pieces_in AFTER INSERT ON pieces BEGIN
  INSERT INTO words(rowid, text) VALUES (new.id, new.text); END;
CREATE TRIGGER IF NOT EXISTS pieces_out AFTER DELETE ON pieces BEGIN
  INSERT INTO words(words, rowid, text) VALUES ('delete', old.id, old.text); END;
"""
PIECE, OVERLAP = 900, 150
KINDS = {".md", ".txt", ".pdf"}


def cut(text: str) -> list[str]:
    """Pieces of about 900 letters that end between paragraphs or sentences, with a little overlap."""
    text = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n")).strip()
    out, at = [], 0
    while at < len(text):
        end = min(len(text), at + PIECE)
        if end < len(text):
            window = text[at + PIECE // 2:end]
            for mark in ("\n\n", "\n", ". ", " "):
                near = window.rfind(mark)
                if near >= 0:
                    end = at + PIECE // 2 + near + len(mark)
                    break
        piece = text[at:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        at = max(at + 1, end - OVERLAP)
    return out


def read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    return path.read_text(encoding="utf-8", errors="replace")


def documents(folder: str) -> dict[str, Path]:
    root = Path(folder).expanduser()
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*")
            if p.suffix.lower() in KINDS and p.is_file() and p.stat().st_size < 20_000_000}


class Memory:
    def __init__(self, hub: Hub) -> None:
        self.hub, self.store = hub, hub.store
        self.cfg = hub.cfg.memory
        self.store.script(SCHEMA)

    def facts(self) -> list[str]:
        return [r["text"] for r in self.store.all("SELECT text FROM facts ORDER BY id")]

    async def embed(self, texts: list[str]) -> list[np.ndarray] | None:
        """Vectors of length one, or None when there is no embeddings server or it is away."""
        if not self.cfg.embeddings_url or not texts:
            return None
        try:
            reply = await self.hub.http.post(self.cfg.embeddings_url.rstrip("/") + "/embeddings", timeout=60, json={
                "model": self.cfg.embeddings_model, "input": texts, "encoding_format": "float"})
            reply.raise_for_status()
            rows = sorted(reply.json()["data"], key=lambda d: d["index"])
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            log.warning("embeddings: %s", type(exc).__name__)
            return None
        out = [np.asarray(r["embedding"], dtype=np.float32) for r in rows]
        return [v / (np.linalg.norm(v) or 1) for v in out]

    async def learn(self, source: str, text: str) -> int:
        """Take in a document, or its newer version. Unchanged ones cost nothing."""
        mark = hashlib.sha256(text.encode()).hexdigest()
        if self.store.one("SELECT 1 AS x FROM pieces WHERE source=? AND mark=? LIMIT 1", source, mark):
            return 0
        pieces = cut(text)
        vectors: list[np.ndarray] = []
        for i in range(0, len(pieces), 32):
            got = await self.embed(pieces[i:i + 32])
            if got is None:
                vectors = []
                break
            vectors += got
        self.store.run("DELETE FROM pieces WHERE source=?", source)
        for n, piece in enumerate(pieces):
            self.store.run("INSERT INTO pieces(source,part,text,mark,vector) VALUES(?,?,?,?,?)", source, n, piece, mark,
                           vectors[n].tobytes() if vectors else None)
        return len(pieces)

    async def learn_folder(self) -> int:
        """Read the notes folder. Files that are gone are forgotten."""
        if not self.cfg.notes_folder:
            return 0
        names = await asyncio.to_thread(documents, self.cfg.notes_folder)
        for row in self.store.all("SELECT DISTINCT source FROM pieces"):
            if row["source"] not in names:
                self.store.run("DELETE FROM pieces WHERE source=?", row["source"])
        count = 0
        for name, path in names.items():
            try:
                count += await self.learn(name, await asyncio.to_thread(read_file, path))
            except Exception as exc:
                log.warning("%s could not be read: %s", name, type(exc).__name__)
        return count

    async def search(self, question: str, limit: int = 5) -> list[dict[str, Any]]:
        """Reciprocal rank fusion: a piece near the top of either list does well, one near the top of both does best."""
        terms = re.findall(r"\w{2,}", question)
        ranks: dict[int, float] = {}
        if terms:
            query = " OR ".join(f'"{t}"' for t in terms[:24])
            for n, r in enumerate(self.store.all("SELECT rowid AS id FROM words WHERE words MATCH ? ORDER BY rank "
                                                 "LIMIT 30", query)):
                ranks[r["id"]] = ranks.get(r["id"], 0) + 1 / (60 + n)
        vector = await self.embed([question])
        if vector:
            rows = [r for r in self.store.all("SELECT id, vector FROM pieces WHERE vector IS NOT NULL")
                    if len(r["vector"]) == vector[0].nbytes]
            if rows:
                scores = np.stack([np.frombuffer(r["vector"], np.float32) for r in rows]) @ vector[0]
                for n, i in enumerate(np.argsort(-scores)[:30]):
                    if scores[i] > 0.2:
                        ranks[rows[i]["id"]] = ranks.get(rows[i]["id"], 0) + 1 / (60 + n)
        best = sorted(ranks, key=lambda i: -ranks[i])[:limit]
        found = {r["id"]: r for r in self.store.all(
            f"SELECT id,source,part,text FROM pieces WHERE id IN ({','.join('?' * len(best))})", *best)} if best else {}
        return [found[i] for i in best]


def register(hub: Hub) -> Memory:
    me = Memory(hub)
    store: Store = hub.store

    @hub.toolbox.tool(private=True, guarded=True)
    def remember(fact: Annotated[str, Field(min_length=3, max_length=400, description="One lasting fact, in full")]
                 ) -> str:
        """Remember something about them for good, when they ask or it will clearly matter later."""
        store.run("INSERT INTO facts(text,at) VALUES(?,?)", fact.strip(), iso(now_utc()))
        return "Remembered."

    @hub.toolbox.tool(private=True)
    def list_facts() -> Any:
        """Everything you were asked to remember, with ids for forget."""
        return store.all("SELECT id,text FROM facts ORDER BY id") or "Nothing yet."

    @hub.toolbox.tool(private=True)
    def forget(id: int) -> str:
        """Forget one remembered fact."""
        return "Forgotten." if store.run("DELETE FROM facts WHERE id=?", id) else "There is no such fact."

    if hub.cfg.memory.notes_folder:
        @hub.toolbox.tool(private=True)
        async def search_notes(question: Annotated[str, Field(min_length=2, max_length=300)]) -> Any:
            """Search their class notes and documents. Say which file an answer came from."""
            found = await me.search(question)
            return Result("\n\n".join(f"[{r['source']}]\n{r['text']}" for r in found) or "Nothing in the notes matches.",
                          outside="their notes folder" if found else "")

    return me
