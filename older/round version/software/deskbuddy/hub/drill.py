"""Study sessions on the screen: flashcards, quizzes and speaking practice.

A session runs without the language model. The robot reads a card, listens, says whether it was right and moves on, so
each step takes as long as the speech and nothing more, and it works with no internet.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Annotated, Any

from pydantic import BaseModel, Field

from ..problem import ToolProblem
from ..speech_text import Phrase
from ..tutor import RATINGS, Lang, NewCard, compare, matches, plain

if TYPE_CHECKING:
    from .app import Hub

STOP = r"(stop|quit|end|enough|i'm done|that's enough|stop (the )?(review|practice|quiz|(flash ?)?cards))"
ON = r"(next|next one|ok|okay|continue|go on|yes|yeah|got it|suivant)"
AGAIN = r"(again|repeat|say (it|that) again|one more time|pardon|encore|try again|let me try again)"


class Question(BaseModel):
    question: Annotated[str, Field(min_length=1, max_length=300)]
    choices: Annotated[list[Annotated[str, Field(min_length=1, max_length=120)]], Field(min_length=2, max_length=4)]
    answer: Annotated[int, Field(ge=0, le=3, description="Index of the right choice, counting from 0")]
    why: Annotated[str, Field(max_length=300, description="One sentence that explains the answer")]


class Line(BaseModel):
    french: Annotated[str, Field(min_length=1, max_length=160)]
    english: Annotated[str, Field(max_length=160)] = ""


@dataclass
class Review:
    queue: list[dict[str, Any]]
    title: str
    total: int
    done: int = 0
    right: int = 0
    flipped: bool = False
    suggested: str = ""
    again: set[str] = field(default_factory=set)


@dataclass
class Quiz:
    title: str
    questions: list[Question]
    seconds: int = 0
    at: int = 0
    right: int = 0
    picked: int | None = None  # -1 when the time ran out
    missed: list[Question] = field(default_factory=list)


@dataclass
class Speaking:
    lines: list[Line]
    at: int = 0
    tries: int = 0
    scores: list[int] = field(default_factory=list)
    said: Any = None


class Drill:
    def __init__(self, hub: Hub) -> None:
        self.hub, self.tutor = hub, hub.tutor
        self.now: Review | Quiz | Speaking | None = None
        self._next_pop: datetime | None = None
        self.offered = False

    def end(self) -> None:
        self.now, self.offered = None, False

    # -- flashcards -------------------------------------------------------------------------------

    def start(self, deck: str, limit: int, title: str = "") -> int:
        cards = self.tutor.pick(deck, limit)
        if cards:
            self.now = Review(cards, title or deck or "Cards", len(cards))
            self._card(aloud=True)
        return len(cards)

    def _card(self, aloud: bool = False) -> None:
        r = self.now
        assert isinstance(r, Review)
        c = r.queue[0]
        if aloud:
            r.flipped, r.suggested = False, ""
        self.hub.show("card", title=r.title, front=c["front"], front_lang=c["front_lang"], back_lang=c["back_lang"],
                      back=c["back"] if r.flipped else "", note=c["note"] if r.flipped else "", flipped=r.flipped,
                      suggested=r.suggested, done=r.done, total=r.total)
        if aloud:
            self.hub.speak([Phrase(c["front"], c["front_lang"])], listen=True, learning=True)

    def flip(self, said: str = "") -> None:
        r = self.now
        if not isinstance(r, Review) or r.flipped:
            return
        c = r.queue[0]
        r.flipped = True
        back = Phrase(c["back"], c["back_lang"])
        lead = []
        if said:
            right = matches(said, c["back"])
            r.suggested = "good" if right else "again"
            lead = [Phrase(random.choice(["Yes.", "Right.", "That's it."]) if right else "Not quite. It's")]
            self.hub.feel("nod" if right else "curious")
        self._card()
        self.hub.speak([*lead, back], listen=True, learning=True)

    def rate(self, rating: str) -> None:
        r = self.now
        if not isinstance(r, Review) or not r.flipped or rating not in RATINGS:
            return
        card = r.queue.pop(0)
        self.tutor.grade(card["id"], rating)
        r.done += 1
        r.right += rating != "again"
        if rating == "again" and card["id"] not in r.again:
            r.again.add(card["id"])  # a missed card comes round once more before the session ends
            r.queue.insert(min(4, len(r.queue)), card)
            r.total += 1
        if r.queue:
            self._card(aloud=True)
        else:
            self._finish_review(r)

    def _finish_review(self, r: Review) -> None:
        self.end()
        self.hub.show("summary", title="Cards done", done=r.done, right=r.right,
                      streak=self.tutor.stats()["day_streak"])
        self.hub.feel("happy")
        if r.done:
            score = "all of them right" if r.right == r.done else f"{r.right} right"
            self.hub.speak(f"Done. {r.done} card{'s' * (r.done != 1)}, {score}.")
        self.hub.publish_status()

    # -- quizzes ----------------------------------------------------------------------------------

    def begin_quiz(self, title: str, questions: list[Question], seconds: int = 0) -> None:
        for q in questions:
            if q.answer >= len(q.choices):
                raise ToolProblem(f"The answer index is out of range for: {q.question}")
        self.now = Quiz(title, questions, seconds)
        self._question()

    def _question(self) -> None:
        z = self.now
        assert isinstance(z, Quiz)
        q = z.questions[z.at]
        shown = z.picked is not None
        self.hub.show("quiz", title=z.title, number=z.at + 1, total=len(z.questions), question=q.question,
                      choices=q.choices, picked=z.picked, answer=q.answer if shown else None, why=q.why if shown else "",
                      seconds=0 if shown else z.seconds)
        if not shown:
            letters = " ".join(f"{'ABCD'[i]}: {c}." for i, c in enumerate(q.choices))
            self.hub.speak(f"{q.question} {letters}", listen=True, learning=True)

    def answer(self, choice: int) -> None:
        """A choice counted from 0, or -1 when the time ran out."""
        z = self.now
        if not isinstance(z, Quiz) or z.picked is not None or not -1 <= choice < len(z.questions[z.at].choices):
            return
        q = z.questions[z.at]
        z.picked = choice
        if choice == q.answer:
            z.right += 1
            lead = "Yes."
        else:
            z.missed.append(q)
            lead = f"{'Time. ' if choice == -1 else ''}It's {'ABCD'[q.answer]}, {q.choices[q.answer]}."
        self.hub.feel("nod" if choice == q.answer else "curious")
        self._question()
        self.hub.speak(f"{lead} {q.why}", listen=True, learning=True)

    def _next_question(self, z: Quiz) -> None:
        z.at, z.picked = z.at + 1, None
        if z.at < len(z.questions):
            self._question()
            return
        self.end()
        if z.missed:
            self.tutor.add("Missed questions", [NewCard(front=q.question, back=q.choices[q.answer], note=q.why)
                                                for q in z.missed])
        self.hub.show("summary", title=z.title, done=len(z.questions), right=z.right, streak=None,
                      note="The ones you missed are now flashcards." if z.missed else "")
        self.hub.feel("happy" if z.right * 2 >= len(z.questions) else "nod")
        self.hub.speak(f"{z.right} out of {len(z.questions)}."
                       + (" I made flashcards from the ones you missed." if z.missed else " Clean sweep."))

    # -- speaking ---------------------------------------------------------------------------------

    def begin_speaking(self, lines: list[Line]) -> None:
        self.now = Speaking(lines)
        self._line(aloud=True)

    def speaking_from_cards(self) -> bool:
        """Lines from the French side of the cards, so it works with no model at all."""
        rows = self.hub.store.all("SELECT front, back FROM cards WHERE back_lang='fr' AND first_seen IS NOT NULL "
                                  "ORDER BY RANDOM() LIMIT 6")
        rows += self.hub.store.all("SELECT front, back FROM cards WHERE back_lang='fr' AND first_seen IS NULL "
                                   "ORDER BY LENGTH(back) > 12 DESC, RANDOM() LIMIT ?", 6 - len(rows))
        if not rows:
            self.hub.speak("There are no French cards to practise with yet.")
            return True
        self.begin_speaking([Line(french=re.split(r"\s*[/;(]", r["back"])[0], english=r["front"]) for r in rows])
        return True

    def _line(self, aloud: bool = False) -> None:
        s = self.now
        assert isinstance(s, Speaking)
        line = s.lines[s.at]
        words = s.said.words if s.said else [(w, "") for w in line.french.split()]
        self.hub.show("say", french=line.french, english=line.english, words=words, hints=s.said.hints if s.said else [],
                      score=s.said.score if s.said else None, number=s.at + 1, total=len(s.lines))
        if aloud:
            self.hub.speak([Phrase(line.french, "fr")], listen=True, learning=True)

    def attempt(self, heard: str) -> None:
        s = self.now
        assert isinstance(s, Speaking)
        line = s.lines[s.at]
        s.said, s.tries = compare(line.french, heard), s.tries + 1
        self._line()
        if s.said.score >= 85:
            self.hub.feel("happy" if s.said.score == 100 else "nod")
            s.scores.append(s.said.score)
            self.hub.speak(random.choice(["Very clear.", "I understood every word.", "Nice."])
                           if s.said.score == 100 else "Good. I understood that.", listen=True, learning=True)
        elif s.tries < 3:
            self.hub.feel("curious")
            word, tip = s.said.hints[0]
            self.hub.speak([Phrase("Nearly. Listen for"), Phrase(word, "fr"), Phrase(tip), Phrase(line.french, "fr")],
                           listen=True, learning=True)
        else:
            s.scores.append(s.said.score)
            self.hub.speak("That's a hard one. Let's come back to it. Say next when you're ready.", listen=True,
                           learning=True)

    def _next_line(self, s: Speaking) -> None:
        s.at, s.tries, s.said = s.at + 1, 0, None
        if s.at < len(s.lines):
            self._line(aloud=True)
            return
        self.end()
        clear = sum(x >= 85 for x in s.scores)
        self.hub.show("summary", title="Speaking", done=len(s.lines), right=clear, streak=None, note="")
        self.hub.feel("happy")
        self.hub.speak([Phrase("Bravo !", "fr"), Phrase(f"{clear} of {len(s.lines)} came through clearly.")])

    # -- moving on, by voice or by finger ---------------------------------------------------------

    def next(self) -> None:
        d = self.now
        if isinstance(d, Quiz) and d.picked is not None:
            self._next_question(d)
        elif isinstance(d, Speaking):
            self._next_line(d)
        elif isinstance(d, Review):
            self.rate(d.suggested or "good") if d.flipped else self.flip()

    def replay(self) -> None:
        d = self.now
        if isinstance(d, Speaking):
            self.hub.speak([Phrase(d.lines[d.at].french, "fr")], listen=True, learning=True)
        elif isinstance(d, Review):
            c = d.queue[0]
            self.hub.speak([Phrase(c["back"], c["back_lang"]) if d.flipped else Phrase(c["front"], c["front_lang"])],
                           listen=True, learning=True)
        elif isinstance(d, Quiz) and d.picked is None:
            self._question()

    def stop(self) -> None:
        d = self.now
        if isinstance(d, Review) and d.done:
            self._finish_review(d)
            return
        self.end()
        self.hub.show_face()
        self.hub.speak("All right.")

    def hear(self, text: str) -> bool:
        """Spoken words during a session. False hands them to the language model."""
        d, words = self.now, plain(text)
        if d is None:
            return False
        if re.fullmatch(STOP, words):
            self.stop()
        elif re.fullmatch(AGAIN, words) and not (isinstance(d, Review) and d.flipped):
            self.replay()
        elif isinstance(d, Quiz):
            return self._hear_quiz(d, words)
        elif isinstance(d, Speaking):
            done = d.said is not None and (d.said.score >= 85 or d.tries >= 3)
            if re.fullmatch(ON, words) and (done or words in ("next", "next one", "suivant")):
                self._next_line(d)
            elif re.match(r"(why|how do|what does|what is|explain)\b", words):
                return False
            else:
                self.attempt(text)
        elif not d.flipped:
            if re.fullmatch(r"(show|show me|flip|flip it|i don't know|no idea|pass|skip|show (me )?the answer|"
                            r"je ne sais pas)", words):
                d.suggested = "again"
                self.flip()
            elif re.match(r"(why|how|what|when|who|where|can you|explain|tell me|hey)\b", words) \
                    and not matches(text, d.queue[0]["back"]):
                return False
            else:
                self.flip(text)
        elif words in RATINGS:
            self.rate(words)
        elif re.fullmatch(ON, words):
            self.rate(d.suggested or "good")
        else:
            return False
        return True

    def _hear_quiz(self, z: Quiz, words: str) -> bool:
        if z.picked is not None:
            if re.fullmatch(ON, words):
                self._next_question(z)
                return True
            return False
        letter = re.fullmatch(r"(?:the answer is |i think it's |it's |is it |i think |maybe |option |answer |letter )*"
                              r"(a|b|c|d|be|bee|see|sea|dee|eh|ay)", words)
        choices = z.questions[z.at].choices
        if letter:
            sounds = {"be": 1, "bee": 1, "see": 2, "sea": 2, "dee": 3, "eh": 0, "ay": 0}
            choice = sounds.get(letter[1], "abcd".find(letter[1]))
            if choice >= len(choices):
                return False
            self.answer(choice)
            return True
        close = [i for i, c in enumerate(choices) if matches(words, c)]
        if len(close) == 1:
            self.answer(close[0])
            return True
        return False

    # -- pop quizzes ------------------------------------------------------------------------------

    def _plan_pop(self, now: datetime) -> datetime:
        """A random moment, so it is a surprise, spread over the hours you chose."""
        cfg = self.hub.cfg.study
        start, end = cfg.pop_quiz_hours
        slot = timedelta(hours=max(1, end - start)) / cfg.pop_quizzes_per_day
        begin = datetime.combine(now.date(), time(start), now.tzinfo)
        for day in range(2):
            for n in range(cfg.pop_quizzes_per_day):
                opens = begin + timedelta(days=day) + slot * n
                if opens > now:
                    return opens + slot * random.random()
        return begin + timedelta(days=2)

    async def tick(self) -> None:
        if not self.hub.cfg.study.pop_quizzes:
            return
        now = self.hub.now()
        self._next_pop = self._next_pop or self._plan_pop(now)
        if now < self._next_pop:
            return
        self._next_pop = self._plan_pop(now)
        if self.hub.busy() or self.hub.quiet_now() or not self.hub.someone_here() or not self.tutor.pick("", 3):
            return
        self.offered = True
        self.hub.show("pop")
        self.hub.feel("perk")
        self.hub.speak("Pop quiz! Three quick cards. Ready?", listen=True)

    def accept(self, yes: bool) -> None:
        self.offered = False
        if not yes or not self.start("", 3, "Pop quiz"):
            self.hub.show_face()
            self.hub.speak("Another time, then.")


def register(hub: Hub) -> Drill:
    me = Drill(hub)
    tool, tutor = hub.toolbox.tool, hub.tutor

    @tool()
    def list_decks() -> Any:
        """The flashcard decks, with how many cards are due, and today's study numbers."""
        return {"decks": tutor.decks(), **tutor.stats()}

    @tool()
    def make_flashcards(deck: Annotated[str, Field(min_length=1, max_length=80)],
                        cards: Annotated[list[NewCard], Field(min_length=1, max_length=60)],
                        front_language: Lang = "en", back_language: Lang = "en") -> str:
        """Add flashcards to a deck, creating it if needed. One fact per card. Fronts are questions or cues, backs are
        short answers that can be said aloud. For vocabulary put English on the front and French, with its article, on
        the back. Languages only matter for a new deck."""
        added = tutor.add(deck, cards, front_language, back_language)
        hub.show("list", title=f"{added} new cards", empty="Nothing new",
                 items=[{"text": c.front, "detail": c.back} for c in cards[:12]])
        return f"Added {added} cards." + (f" {len(cards) - added} were already there." if added < len(cards) else "")

    @tool()
    def review_flashcards(deck: Annotated[str, Field(description="Deck name, or empty for everything due")] = "",
                          limit: Annotated[int, Field(ge=1, le=100)] = 20) -> str:
        """Start a flashcard session. The robot runs it itself: it reads each card, listens to the answer and schedules
        the next review. After calling this, say nothing."""
        if not me.start(tutor.deck(deck) if deck else "", limit):
            return "Nothing is due there and today's new cards are done. Offer to add some or to quiz them instead."
        return "Started. The first card is being read out now, so add nothing."

    @tool()
    def start_quiz(title: Annotated[str, Field(max_length=60)],
                   questions: Annotated[list[Question], Field(min_length=1, max_length=20)],
                   seconds_each: Annotated[int, Field(ge=0, le=120, description="0 for no time limit")] = 0) -> str:
        """Run a multiple-choice quiz on the screen. Write the questions yourself, on whatever they are studying: clear,
        one right answer, believable wrong ones, the right answer in varied positions, short choices. The robot asks
        them and keeps score by itself. After calling this, say nothing."""
        me.begin_quiz(title, questions, seconds_each)
        return "The quiz is running and the first question is being read out, so add nothing."

    @tool()
    def practise_speaking(lines: Annotated[list[Line], Field(min_length=1, max_length=12)]) -> str:
        """Speaking practice: the robot says each French line, listens, and shows which words came through. Choose
        lines at their level, short and useful. After calling this, say nothing."""
        me.begin_speaking(lines)
        return "Practice is running and the first line is being read out, so add nothing."

    @tool()
    def french_mode(on: bool, scene: Annotated[str, Field(max_length=200, description=(
            "For role play, like: ordering in a café"))] = "") -> str:
        """Turn French conversation practice on or off. While it's on, speak mostly French at their level."""
        hub.set_french(on, scene)
        return "French practice is on." if on else "French practice is off."

    @tool()
    def find_cards(search: Annotated[str, Field(min_length=1, max_length=100)]) -> Any:
        """Look for flashcards that contain some words."""
        like = f"%{search}%"
        return hub.store.all("SELECT deck,front,back,note,due FROM cards WHERE front LIKE ? OR back LIKE ? LIMIT 30",
                             like, like) or "None."

    return me


