"""The study engine: decks, spaced repetition, answer checking and French speaking practice.

Reviews are the truth. A card's schedule is worked out from its reviews in time order, so two machines that each
saw some of them agree completely once they have swapped lists, no matter who sent what first.
"""

from __future__ import annotations

import csv
import difflib
import io
import re
import unicodedata
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Literal

from fsrs import Card, Rating, Scheduler, State
from pydantic import BaseModel, Field

from .problem import ToolProblem
from .store import Store, from_iso, iso, new_id, now_utc

STARTER = Path(__file__).parent / "data" / "french_starter.csv"
STARTER_NAME = "French starter"
RATINGS = {"again": Rating.Again, "hard": Rating.Hard, "good": Rating.Good, "easy": Rating.Easy}
CARD_COLUMNS = ("id", "deck", "front", "back", "note", "front_lang", "back_lang", "added")
Lang = Literal["en", "fr"]
_NAMESPACE = uuid.UUID("6a1d3b1e-3c5f-4c0e-9a35-0d5c2f6f3a77")


class NewCard(BaseModel):
    front: str = Field(min_length=1, max_length=500)
    back: str = Field(min_length=1, max_length=800)
    note: str = Field("", max_length=500)


def card_id(deck: str, front: str, back: str) -> str:
    """The same card gets the same id on every machine."""
    return uuid.uuid5(_NAMESPACE, "\x1f".join((deck.strip().lower(), front.strip(), back.strip()))).hex


def plain(text: str, accents: bool = False) -> str:
    text = re.sub(r"\([^)]*\)", " ", text.lower().replace("’", "'").replace("œ", "oe").replace("æ", "ae"))
    if not accents:
        text = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return re.sub(r"[^\w']+", " ", text).strip()


ARTICLES = re.compile(r"^(?:the|a|an|to|le|la|les|un|une|des|l')\s*")


def matches(said: str, wanted: str) -> bool:
    """Is a spoken answer right? Forgiving about accents, articles and small slips of the ear."""
    mine = plain(said)
    if not mine:
        return False
    for option in re.split(r"\s*[/;]\s*|\s+or\s+", wanted):
        target = plain(option)
        if not target:
            continue
        bare = ARTICLES.sub("", target)
        if mine == target or ARTICLES.sub("", mine) == bare:
            return True
        if len(bare) >= 4 and re.search(rf"\b{re.escape(bare)}\b", mine) and len(mine) < len(target) + 25:
            return True
        if len(target) >= 6 and difflib.SequenceMatcher(None, mine, target).ratio() >= 0.86:
            return True
    return False


# -- speaking practice ----------------------------------------------------------------------------

# What usually goes wrong in a word that wasn't understood, for English speakers. First match wins.
SOUNDS: list[tuple[str, str]] = [
    (r"ouille|euille|eil|ail|ille$", "The double L is a Y sound here."),
    (r"ou", "OU is like the oo in food."),
    (r"(?<![eoa])u(?!i)(?!n(?![eaiou]))", "U: say ee, then round your lips."),
    (r"ui", "UI is one quick glide, close to wee."),
    (r"(on|om)(?![aeiouyn])", "ON is nasal: stop before the N."),
    (r"(an|am|en|em)(?![aeiouyn])", "AN and EN are nasal: open mouth, no N."),
    (r"(in|im|ain|ein|un)(?![aeiouyn])", "IN is nasal, like the a in bank without the nk."),
    (r"eu|oeu", "EU: say eh with rounded lips."),
    (r"é|er$|ez$", "É is a short, tight ay."),
    (r"gn", "GN is like the ny in canyon."),
    (r"ch", "CH is a soft sh."),
    (r"^h", "The H is silent."),
    (r"r", "The R comes from the back of the throat."),
    (r"[tdspx]$", "The last letter is silent."),
]


def hint(word: str) -> str:
    low = word.lower()
    return next((words for pattern, words in SOUNDS if re.search(pattern, low)), "Say it slowly, every vowel clear.")


def _sound(word: str) -> str:
    """A rough key for how a French word sounds, so parle, parles and parlent count as the same word heard."""
    w = re.sub(r"['’ -]", "", plain(word, accents=True).replace("'", ""))
    w = re.sub(r"(ées|ée|és|er|ez|é)$", "E", w)
    w = plain(re.sub(r"(aient|ais|ait|aît)$", "ai", w)) if not w.endswith("E") else plain(w[:-1]) + "E"
    if len(w) > 4 and w.endswith("ent"):
        w = w[:-2]
    w = re.sub(r"[sx]$", "", w) if len(w) > 2 else w
    if w.endswith("e") and len(w) > 2:
        return w[:-1] + ("+" if w[-2] not in "aeiouy" else "")  # a silent E lets the consonant before it sound
    return re.sub(r"[tdpsxz]+$", "", w) or w


@dataclass(frozen=True)
class Said:
    """How a spoken line compares with the line that was wanted."""

    words: list[tuple[str, str]]  # (word as written, "good" | "close" | "missed")
    score: int  # 0 to 100
    hints: list[tuple[str, str]]  # (word, what to try)


def compare(target: str, heard: str) -> Said:
    """Word by word: which ones a listener understood.

    A speech recogniser quietly repairs accents, so this can say "that word didn't come through". It can't say
    "your R sounds English", and nothing here pretends to.
    """
    written = re.findall(r"[\w'’-]+", target)
    wanted = [plain(w) for w in written]
    joined = [_sound(w) for w in written]
    ears = [_sound(w) for w in re.findall(r"[\w'’-]+", heard)]
    marks = ["missed"] * len(written)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, joined, ears, autojunk=False).get_opcodes():
        if tag == "equal":
            marks[i1:i2] = ["good"] * (i2 - i1)
        elif tag == "replace":
            rest = ears[j1:j2]
            for i in range(i1, i2):
                near = max((difflib.SequenceMatcher(None, joined[i], r).ratio() for r in rest), default=0.0)
                if near >= 0.72 or joined[i] in "".join(rest):
                    marks[i] = "close"
    points = {"good": 1.0, "close": 0.6, "missed": 0.0}
    total = sum(max(1, len(w)) for w in wanted) or 1
    score = round(100 * sum(points[m] * max(1, len(w)) for m, w in zip(marks, wanted, strict=True)) / total)
    return Said(list(zip(written, marks, strict=True)), score,
                [(w, hint(w)) for w, m in zip(written, marks, strict=True) if m != "good"][:2])


# -- cards and schedules --------------------------------------------------------------------------


class Tutor:
    def __init__(self, store: Store, now: Callable[[], datetime], new_per_day: int = 15) -> None:
        self.store = store
        self._now = now  # local time, with a zone
        self._new_per_day = new_per_day
        self.scheduler = Scheduler(desired_retention=0.9, enable_fuzzing=False)

    def decks(self) -> list[dict[str, Any]]:
        return self.store.all(
            "SELECT deck AS name, COUNT(*) AS cards, SUM(due IS NOT NULL AND due<=?) AS due, SUM(due IS NULL) AS new "
            "FROM cards GROUP BY deck ORDER BY deck", iso(now_utc()))

    def deck(self, name: str) -> str:
        row = self.store.one("SELECT deck FROM cards WHERE deck=? LIMIT 1", name.strip())
        if row is None:
            names = ", ".join(d["name"] for d in self.decks()) or "none yet"
            raise ToolProblem(f"There is no deck called {name!r}. The decks are: {names}.")
        return str(row["deck"])

    def add(self, deck: str, cards: Iterable[NewCard], front_lang: Lang = "en", back_lang: Lang = "en") -> int:
        deck = deck.strip()
        known = self.store.one("SELECT deck, front_lang, back_lang FROM cards WHERE deck=? LIMIT 1", deck)
        if known:
            deck, front_lang, back_lang = known["deck"], known["front_lang"], known["back_lang"]
        at = iso(now_utc())
        return sum(self.store.run(
            "INSERT OR IGNORE INTO cards(id,deck,front,back,note,front_lang,back_lang,added) VALUES(?,?,?,?,?,?,?,?)",
            card_id(deck, c.front, c.back), deck, c.front.strip(), c.back.strip(), c.note.strip(), front_lang,
            back_lang, at) for c in cards)

    def import_text(self, deck: str, text: str, front_lang: Lang, back_lang: Lang) -> int:
        """CSV, or the text file Anki exports. Two columns are front and back; a third is a note."""
        lines = [line for line in text.lstrip("\ufeff").splitlines() if line.strip() and not line.startswith("#")]
        if not lines:
            raise ToolProblem("That file has no cards in it.")
        mark = "\t" if sum("\t" in line for line in lines) > len(lines) / 2 else ","
        rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=mark))
        if rows and [c.strip().lower() for c in rows[0][:2]] == ["front", "back"]:
            rows = rows[1:]
        cards = []
        for row in rows:
            cells = [re.sub(r"<[^>]+>", " ", c).strip() for c in row]
            if len(cells) >= 2 and cells[0] and cells[1]:
                cards.append(NewCard(front=cells[0][:500], back=cells[1][:800],
                                     note=cells[2][:500] if len(cells) > 2 else ""))
        if not cards:
            raise ToolProblem("No line had both a front and a back.")
        return self.add(deck, cards, front_lang, back_lang)

    def install_starter(self) -> int:
        if self.store.get("starter"):
            return 0
        self.store.put("starter", True)
        return self.import_text(STARTER_NAME, STARTER.read_text(encoding="utf-8"), "en", "fr")

    # -- what to study ----------------------------------------------------------------------------

    def _day_start(self) -> str:
        """The study day turns over at four in the morning, not at midnight."""
        now = self._now()
        day = now.date() - (timedelta(days=1) if now.hour < 4 else timedelta())
        return iso(datetime.combine(day, time(4), now.tzinfo))

    def pick(self, deck: str = "", limit: int = 20) -> list[dict[str, Any]]:
        mine, args = (" AND deck=?", (deck,)) if deck else ("", ())
        due = self.store.all(f"SELECT * FROM cards WHERE due<=?{mine} ORDER BY due LIMIT ?", iso(now_utc()), *args,
                             limit)
        met = self.store.one("SELECT COUNT(*) AS n FROM cards WHERE first_seen>=?", self._day_start()) or {"n": 0}
        room = min(limit - len(due), max(0, self._new_per_day - met["n"]))
        return due + self.store.all(f"SELECT * FROM cards WHERE due IS NULL{mine} ORDER BY added, rowid LIMIT ?",
                                    *args, max(0, room))

    def grade(self, card: str, rating: str, at: datetime | None = None) -> datetime:
        """Record one review. Returns when the card comes back."""
        if self.store.one("SELECT id FROM cards WHERE id=?", card) is None:
            raise ToolProblem("That card is gone.")
        self.store.run("INSERT INTO reviews(id,card,rating,at) VALUES(?,?,?,?)", new_id(), card,
                       int(RATINGS[rating]), iso(at or now_utc()))
        return self._work_out(card)

    def _work_out(self, card: str) -> datetime:
        reviews = self.store.all("SELECT rating, at FROM reviews WHERE card=? ORDER BY at, id", card)
        state, lapses = Card(card_id=1), 0
        for r in reviews:
            at = from_iso(r["at"])
            lapses += state.state == State.Review and r["rating"] == Rating.Again
            state, _ = self.scheduler.review_card(state, Rating(r["rating"]), at)
        self.store.run("UPDATE cards SET fsrs=?, due=?, reps=?, lapses=?, first_seen=? WHERE id=?", state.to_json(),
                       iso(state.due), len(reviews), lapses, reviews[0]["at"], card)
        return state.due

    def stats(self) -> dict[str, Any]:
        today = self.store.one("SELECT COUNT(*) AS n, COALESCE(SUM(rating>1),0) AS ok FROM reviews WHERE at>=?",
                               self._day_start()) or {"n": 0, "ok": 0}
        tz = self._now().tzinfo
        days = {(from_iso(r["at"]).astimezone(tz) - timedelta(hours=4)).date()
                for r in self.store.all("SELECT DISTINCT at FROM reviews")}
        streak, day = 0, (self._now() - timedelta(hours=4)).date()
        if day not in days:
            day -= timedelta(days=1)
        while day in days:
            streak, day = streak + 1, day - timedelta(days=1)
        waiting = self.store.one("SELECT COUNT(*) AS n FROM cards WHERE due<=?", iso(now_utc())) or {"n": 0}
        return {"reviewed_today": today["n"], "right_today": today["ok"], "day_streak": streak, "due_now": waiting["n"]}

    # -- two machines, one memory -----------------------------------------------------------------

    def export(self, since: str = "") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        cards = self.store.all(f"SELECT {','.join(CARD_COLUMNS)} FROM cards WHERE added>=? ORDER BY added, rowid", since)
        return cards, self.store.all("SELECT id,card,rating,at FROM reviews WHERE at>=? ORDER BY at", since)

    def merge(self, cards: list[dict[str, Any]], reviews: list[dict[str, Any]]) -> int:
        """Take in the other side's rows. Returns how many reviews were new."""
        for c in cards:
            self.store.run(f"INSERT OR IGNORE INTO cards({','.join(CARD_COLUMNS)}) VALUES(?,?,?,?,?,?,?,?)",
                           *(c[k] for k in CARD_COLUMNS))
        touched: set[str] = set()
        fresh = 0
        for r in reviews:
            from_iso(r["at"])  # refuse a malformed time before it reaches the schedule
            if self.store.run("INSERT OR IGNORE INTO reviews(id,card,rating,at) VALUES(?,?,?,?)", r["id"], r["card"],
                              r["rating"], r["at"]):
                fresh += 1
                touched.add(r["card"])
        for card in touched:
            if self.store.one("SELECT id FROM cards WHERE id=?", card):
                self._work_out(card)
        return fresh
