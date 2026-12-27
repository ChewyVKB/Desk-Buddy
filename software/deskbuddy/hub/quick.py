"""Simple requests, answered at once and without a language model.

This is the first stop for every sentence. It saves a second and a fraction of a cent on "set a timer for ten minutes",
and it is what keeps the robot useful when the internet, or the whole hub, is away.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import TYPE_CHECKING

from ..speech_text import Phrase
from ..store import from_iso, iso, now_utc
from ..times import clock, say_length, say_when

if TYPE_CHECKING:
    from .app import Hub

_SMALL = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
          "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
ONES = {word: n for n, word in enumerate(_SMALL)}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
UNITS = {"second": 1, "minute": 60, "hour": 3600}
POLITE = re.compile(r"^(?:(?:hey|ok|okay|please|can you|could you|would you|will you|buddy|um|uh)[ ,]+)+|"
                    r"[ ,]+(?:please|buddy|thanks|thank you|for me)$")


def number(text: str) -> float | None:
    """ "25", "twenty five", "a", "a hundred and ten" and "two and a half" as numbers."""
    text = re.sub(r"^an? half$", "half", text.strip().replace("-", " "))
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return float(text)
    total, seen = 0.0, False
    for word in text.split():
        if word == "and" or (word in ("a", "an") and seen):
            continue
        if word == "hundred":
            total = max(1.0, total) * 100
        elif word in ("a", "an", "half") or word in ONES or word in TENS:
            total += {"a": 1, "an": 1, "half": 0.5}.get(word, ONES.get(word, TENS.get(word, 0)))
        else:
            return None
        seen = True
    return total if seen else None


def length(text: str) -> float | None:
    """ "an hour and twenty minutes" in seconds."""
    text = re.sub(r"\bhalf an hour\b", "30 minutes", text)
    text = re.sub(r"\b(a )?quarter (of an )?hour\b", "15 minutes", text)
    text = re.sub(r"\bhours? and a half\b", "hours and 30 minutes", text)
    text = re.sub(r"\bminutes? and a half\b", "minutes and 30 seconds", text)
    total, rest = 0.0, text
    for m in re.finditer(r"([\w .-]+?)[ -]?(second|minute|hour)s?\b", text):
        amount = number(re.sub(r"^\s*(?:and|,)\s*", "", m[1]))
        if amount is None:
            return None
        total += amount * UNITS[m[2]]
        rest = rest.replace(m[0], "", 1)
    return total if total > 0 and not re.search(r"\w", rest.replace("and", "")) else None


Answer = Callable[["Hub", "re.Match[str]"], Awaitable[bool]]
RULES: list[tuple[re.Pattern[str], Answer]] = []


def rule(pattern: str) -> Callable[[Answer], Answer]:
    def keep(fn: Answer) -> Answer:
        RULES.append((re.compile(pattern), fn))
        return fn

    return keep


@rule(r"(?:set |start )?(?:a |an )?timer for (?P<long>.+?)(?: for (?:the )?(?P<what>[\w ]+))?")
@rule(r"(?:set |start )?(?:a |an )?(?P<long>.+?) timer(?: for (?:the )?(?P<what>[\w ]+))?")
@rule(r"wake me in (?P<long>.+)(?P<what>)")
async def timer(hub: Hub, m: re.Match[str]) -> bool:
    seconds = length(m["long"])
    if not seconds or seconds > 86_400:
        return False
    hub.planner.add("timer", (m["what"] or "").strip(), iso(now_utc() + timedelta(seconds=seconds)))
    hub.show("timer", seconds=round(seconds), label=(m["what"] or "").strip())
    hub.speak(f"{say_length(seconds)}, starting now.".capitalize())
    return True


@rule(r"(?:how (?:long|much time) (?:is )?left|how's my timer|check (?:my|the) timer)(?: on (?:my|the) timer)?")
async def time_left(hub: Hub, _: re.Match[str]) -> bool:
    timers = hub.planner.waiting("timer")
    if not timers:
        hub.speak("There's no timer running.")
        return True
    left = (from_iso(timers[0]["due"]) - now_utc()).total_seconds()
    what = f" on the {timers[0]['text']}" if timers[0]["text"] else ""
    hub.speak(f"{say_length(max(1, left))} left{what}.".capitalize())
    return True


@rule(r"(?:cancel|stop|clear) (?:my |the |all )?(?:\w+ )?timers?")
async def no_timer(hub: Hub, _: re.Match[str]) -> bool:
    count = sum(hub.planner.finish(t["id"]) for t in hub.planner.waiting("timer"))
    hub.show_face()
    hub.speak("Timer cancelled." if count else "There's no timer running.")
    return True


@rule(r"(?:what time is it|what's the time|tell me the time|do you have the time)(?: now| right now)?")
async def the_time(hub: Hub, _: re.Match[str]) -> bool:
    hub.speak(f"It's {clock(hub.now())}.")
    return True


@rule(r"(?:what day is it|what's the date|what's today's date|what is today's date)(?: today)?")
async def the_date(hub: Hub, _: re.Match[str]) -> bool:
    now = hub.now()
    hub.speak(f"It's {now:%A}, {now:%B} {now.day}.")
    return True


@rule(r"(?:add|put) (?P<what>.+?) (?:to|on|in) (?:my |the )?(?P<list>[\w ]+?) list")
async def to_list(hub: Hub, m: re.Match[str]) -> bool:
    things = [t for t in re.split(r"\s*,\s*(?:and )?|\s+and\s+", m["what"]) if t]
    for thing in things:
        hub.planner.add_item(m["list"], thing)
    hub.show_list(m["list"])
    hub.speak(f"Added {' and '.join(things)}.")
    return True


@rule(r"(?:what's|what is|show me|read|read me) (?:on )?(?:my |the )?(?P<list>[\w ]+?) list")
async def the_list(hub: Hub, m: re.Match[str]) -> bool:
    items = hub.show_list(m["list"])
    named = ", ".join(i["text"] for i in items[:6])
    hub.speak(f"{named}{' and more' if len(items) > 6 else ''}." if items else f"Your {m['list']} list is empty.")
    return True


@rule(r"(?:let's |let us |start |do |review |study |go through |quiz me on |test me on )+(?:my |some |the )?"
      r"(?:flash ?)?cards")
@rule(r"(?:let's |let us )?(?:study|review)(?: time| now)?")
async def cards(hub: Hub, _: re.Match[str]) -> bool:
    if not hub.drill.start("", 20):
        hub.speak("Nothing is due, and today's new cards are done.")
    return True


@rule(r"(?:let's |let us |i want to )?practi[sc]e (?:my )?(?:french )?(?:speaking|pronunciation)")
@rule(r"(?:let's |let us )?(?:do )?(?:a )?(?:speaking|pronunciation) (?:practi[sc]e|drill)")
async def speaking(hub: Hub, _: re.Match[str]) -> bool:
    return hub.drill.speaking_from_cards()


@rule(r"(?:french mode|let's (?:speak|talk|practi[sc]e) french|parlons français|speak french with me)")
async def french_on(hub: Hub, _: re.Match[str]) -> bool:
    hub.set_french(True)
    if hub.has_model():
        return False  # the model opens the conversation
    hub.speak([Phrase("D'accord. On commence par quelques phrases.", "fr")])
    return hub.drill.speaking_from_cards()


@rule(r"(?:stop french|english mode|back to english|let's (?:speak|talk) english|stop speaking french)")
async def french_off(hub: Hub, _: re.Match[str]) -> bool:
    hub.set_french(False)
    hub.speak("Back to English.")
    return True


@rule(r"(?P<do>pause|resume|next|previous|skip|stop)(?: the| this)? (?:music|song|track)")
async def music(hub: Hub, m: re.Match[str]) -> bool:
    hub.music({"skip": "next"}.get(m["do"], m["do"]))
    hub.finish_turn()
    return True


@rule(r"(?:what's|what is) (?:due|next)(?: for (?:school|homework))?|(?:what|do i have any) homework(?: do i have)?")
async def homework(hub: Hub, _: re.Match[str]) -> bool:
    work = hub.planner.show_work()
    first = ", ".join(x for x in (work[0]["title"], work[0].get("when", "")) if x) if work else ""
    hub.speak(f"Next up is {first}." if work else "Nothing is due.")
    return True


@rule(r"(?:what are my|do i have any|list my|show my) reminders")
async def reminders(hub: Hub, _: re.Match[str]) -> bool:
    rows = hub.planner.waiting("reminder")
    now = hub.now()
    hub.show("list", title="Reminders", empty="No reminders", items=[
        {"text": r["text"], "detail": say_when(from_iso(r["due"]).astimezone(hub.cfg.tz), now)} for r in rows])
    hub.speak(f"You have {len(rows)}. First, {rows[0]['text']}." if rows else "You have no reminders.")
    return True


async def answer(hub: Hub, text: str) -> bool:
    """True when the sentence was a simple request and has been dealt with."""
    words = re.sub(r"\s+", " ", re.sub(r"[.!?]+", " ", text.lower().replace("’", "'"))).strip(" ,")
    for _ in range(2):
        words = POLITE.sub("", words).strip(" ,")
    for pattern, work in RULES:
        found = pattern.fullmatch(words)
        if found and await work(hub, found):
            return True
    return False
