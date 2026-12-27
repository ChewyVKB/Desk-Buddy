"""Dates and times: reading what a model or a person writes, and saying them back naturally."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .problem import ToolProblem


def parse_local(text: str, tz: ZoneInfo) -> datetime:
    """An ISO date and time. Without an offset it means the time on your clock."""
    try:
        when = datetime.fromisoformat(text.strip())
    except ValueError:
        raise ToolProblem(f"{text!r} isn't a date and time like 2026-09-01T15:30") from None
    return when.replace(tzinfo=tz) if when.tzinfo is None else when.astimezone(tz)


def parse_day(text: str) -> date:
    try:
        return date.fromisoformat(text.strip()[:10])
    except ValueError:
        raise ToolProblem(f"{text!r} isn't a date like 2026-09-01") from None


def clock(when: datetime) -> str:
    text = when.strftime("%I:%M %p").lstrip("0")
    return text.replace(":00", "")


def day_name(day: date, today: date) -> str:
    gap = (day - today).days
    if gap == 0:
        return "today"
    if gap == 1:
        return "tomorrow"
    if gap == -1:
        return "yesterday"
    if 1 < gap < 7:
        return day.strftime("%A")
    return f"{day.strftime('%A, %B')} {day.day}"


def say_when(when: datetime, now: datetime) -> str:
    return f"{day_name(when.date(), now.date())} at {clock(when)}"


def say_length(seconds: float) -> str:
    left = round(seconds)
    parts = []
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute"), (1, "second")):
        n, left = divmod(left, size)
        if n:
            parts.append(f"{n} {unit}{'s' if n != 1 else ''}")
    return " and ".join(parts[:2]) or "no time"


def next_repeat(due: datetime, repeat: str, tz: ZoneInfo, now: datetime) -> datetime | None:
    """The next time after now, keeping the same time on the clock through daylight-saving changes."""
    if repeat not in ("daily", "weekdays", "weekly"):
        return None
    local = due.astimezone(tz)
    step = 7 if repeat == "weekly" else 1
    while True:
        local = (local.replace(tzinfo=None) + timedelta(days=step)).replace(tzinfo=tz)
        if local > now and not (repeat == "weekdays" and local.weekday() >= 5):
            return local
