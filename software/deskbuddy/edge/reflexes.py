"""What the robot does without asking anybody: its volume, where it looks, sleeping, and its own body language."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..hub.quick import POLITE, number


@dataclass(frozen=True)
class Reflex:
    do: str  # volume, louder, quieter, mute, unmute, look, away, follow, sleep, wake
    value: float = 0.0
    say: str = ""


_RULES: list[tuple[str, Reflex]] = [
    (r"(?:turn (?:it|the volume|yourself) up|louder|speak up|volume up|a (?:bit|little) louder|plus fort)( please)?",
     Reflex("louder")),
    (r"(?:turn (?:it|the volume|yourself) down|quieter|volume down|a (?:bit|little) quieter|lower|moins fort)( please)?",
     Reflex("quieter")),
    (r"(?:mute|mute yourself|be silent|silent mode)", Reflex("mute")),
    (r"(?:unmute|unmute yourself|you can (?:talk|speak) again)", Reflex("unmute", say="I'm back.")),
    (r"(?:look at me|look over here|over here|i'm over here|regarde-moi)", Reflex("look")),
    (r"(?:stop (?:looking at|following|staring at) me|look away|don't (?:look at|follow|stare at) me)",
     Reflex("away", say="Okay, I'll look away.")),
    (r"(?:follow me|you can (?:look at|follow) me(?: again)?|start following me)", Reflex("follow", say="I'm with you.")),
    (r"(?:go to sleep|take a nap|time to sleep|good night|goodnight|bonne nuit)", Reflex("sleep")),
]
_VOLUME = re.compile(r"(?:set |put |turn )?(?:the |your )?volume (?:to |at )?(?P<level>[\w -]+?)(?: percent|%)?")


def reflex(text: str) -> Reflex | None:
    words = re.sub(r"\s+", " ", re.sub(r"[.!?,]+", " ", text.lower().replace("’", "'"))).strip()
    words = POLITE.sub("", words).strip()
    for pattern, what in _RULES:
        if re.fullmatch(pattern, words):
            return what
    found = _VOLUME.fullmatch(words)
    if found:
        level = {"max": 100.0, "full": 100.0, "maximum": 100.0, "half": 50.0}.get(found["level"]) or number(found["level"])
        if level is not None:
            return Reflex("volume", min(100.0, max(0.0, level * 10 if level <= 10 else level)) / 100)
    return None


# How a sentence moves the head. Only its first words count: a "no" in the middle of a story means nothing.
_MOODS = [
    ("nod", r"(?:yes|yep|yeah|sure|exactly|right|correct|absolutely|of course|got it|done|oui|exact|tout à fait)\b"),
    ("shake", r"(?:no\b(?! problem)|nope|not quite|not really|non\b|pas tout à fait)"),
    ("sad", r"(?:sorry|i'm sorry|unfortunately|désolée?)\b"),
    ("happy", r"(?:nice|great|perfect|bravo|well done|super|excellent|parfait|congratulations|happy to)\b"),
]


def mood(text: str) -> str:
    start = text.strip().lower().replace("’", "'")
    for name, pattern in _MOODS:
        if re.match(pattern, start):
            return name
    return "curious" if start.endswith("?") else ""
