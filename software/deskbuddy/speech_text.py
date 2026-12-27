"""Turning a stream of model text into things a voice can say."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

_TAG = re.compile(r"</?fr>", re.I)
_END = re.compile(r"""[.!?…:;]["'»”’)\]]*(?=\s)|\n+""")
_ABBREVIATION = re.compile(
    r"(?:^|[\s(])(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc|e\.g|i\.e|No|approx|a\.m|p\.m|[A-Z]|M|Mme|Mlle)\.$")
SOFT_LIMIT = 220


@dataclass(frozen=True)
class Phrase:
    text: str
    lang: str = "en"


def clean(text: str) -> str:
    """Remove the Markdown a model sometimes writes in spite of being asked not to."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"^\s{0,3}(?:#{1,6}\s+|[-*•]\s+)", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"(?<!\w)[*_](\S(?:[^*_]*\S)?)[*_](?!\w)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def for_screen(text: str) -> str:
    return clean(_TAG.sub("", text))


def split_languages(text: str, lang: str = "en") -> tuple[list[Phrase], str]:
    """Cut text at <fr> tags. Also returns the language still open at the end."""
    out: list[Phrase] = []
    at = 0
    for tag in _TAG.finditer(text):
        piece = clean(text[at:tag.start()])
        if re.search(r"\w", piece):
            out.append(Phrase(piece, lang))
        lang = "en" if tag.group().startswith("</") else "fr"
        at = tag.end()
    piece = clean(text[at:])
    if re.search(r"\w", piece):
        out.append(Phrase(piece, lang))
    return out, lang


class Speaker:
    """Feed it text as it arrives; it gives back whole phrases as soon as each is complete."""

    def __init__(self) -> None:
        self._buffer = ""
        self._lang = "en"

    def feed(self, text: str) -> Iterator[Phrase]:
        self._buffer += text
        while (cut := self._cut()) is not None:
            ready, self._buffer = self._buffer[:cut], self._buffer[cut:]
            yield from self._say(ready)

    def close(self) -> Iterator[Phrase]:
        ready, self._buffer = self._buffer, ""
        yield from self._say(ready)
        self._lang = "en"

    def _cut(self) -> int | None:
        if self._buffer.count("```") % 2:
            return None
        for match in _END.finditer(self._buffer):
            if not _ABBREVIATION.search(self._buffer[:match.end()]):
                return match.end()
        if len(self._buffer) > SOFT_LIMIT:
            comma = self._buffer.rfind(", ", 40, SOFT_LIMIT)
            space = self._buffer.rfind(" ", 40, SOFT_LIMIT)
            at = comma if comma > 0 else space
            return at + 1 if at > 0 else None
        return None

    def _say(self, text: str) -> list[Phrase]:
        phrases, self._lang = split_languages(text, self._lang)
        return phrases


_YES = re.compile(
    r"^(?:(?:um|uh|ok|okay|oh|well|please|buddy|hey)[ ,]*)*"
    r"(yes|yeah|yep|yup|sure|send it|do it|go ahead|go for it|confirm|confirmed|please do|sounds good|"
    r"absolutely|of course|that's right|correct|ok|okay|oui|d'accord|vas-y)"
    r"(?:[ ,]+(?:yes|please|buddy|send it|do it|go ahead|thanks|thank you|that's fine|looks good))*$")
_NO = re.compile(
    r"^(?:(?:um|uh|oh|well|actually|buddy|hey)[ ,]*)*"
    r"(no|nope|nah|don't|do not|stop|cancel|never mind|nevermind|not now|wait|hold on|forget it|leave it|non)\b")


def yes_or_no(text: str) -> bool | None:
    """True or False only when it is clearly one of them. "Yes but change the time" is neither."""
    plain = re.sub(r"[.!?]+", " ", text.lower().replace("’", "'")).strip(" ,")
    plain = re.sub(r"\s+", " ", plain)
    if _NO.match(plain):
        return False
    if _YES.match(plain):
        return True
    return None
