"""Calendars: Google's through its web API, and any other through its private iCal link.

The sign-in is Google's own, done once by you in a browser (`deskbuddy google`). It covers events only: not mail, not
files, not contacts. The lasting key stays in this server's folder.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

import httpx2 as httpx
import icalendar
import recurring_ical_events
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import CallToolResult
from pydantic import Field

from ..problem import ToolProblem
from ..times import clock, day_name, parse_local, say_when
from .base import CHANGES, READS_OUTSIDE, SENDS, Kit, answer, new_server, plain_errors

log = logging.getLogger(__name__)
API = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar.events"
TOKEN_URL = "https://oauth2.googleapis.com/token"
KEEP_SECONDS = 600
LARGEST = 10_000_000
LocalTime = Annotated[str, Field(description="Local date and time, ISO 8601, like 2026-09-01T15:30", max_length=40)]
Day = Annotated[str, Field(description="YYYY-MM-DD", max_length=10)]


def token_path(folder: Path) -> Path:
    return folder / "google.json"


def save_token(folder: Path, refresh: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    fd = os.open(token_path(folder), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"refresh_token": refresh}, f)


class Calendars:
    def __init__(self, kit: Kit) -> None:
        self._kit = kit
        self.cfg = kit.cfg.servers.calendar
        self._access, self._until = "", 0.0
        self._kept: dict[str, tuple[float, Any]] = {}

    @property
    def signed_in(self) -> bool:
        return token_path(self._kit.folder).exists()

    async def _headers(self) -> dict[str, str]:
        if time.monotonic() > self._until:
            if not self.signed_in:
                raise ToolProblem("The calendar isn't connected yet. Run `deskbuddy google` on the hub, or give a "
                                  "private link under servers: calendar: feeds: in buddy.yaml.")
            refresh = json.loads(token_path(self._kit.folder).read_text(encoding="utf-8"))["refresh_token"]
            reply = await self._kit.http.post(TOKEN_URL, data={
                "client_id": self._kit.secrets.get("GOOGLE_CLIENT_ID"),
                "client_secret": self._kit.secrets.get("GOOGLE_CLIENT_SECRET"), "refresh_token": refresh,
                "grant_type": "refresh_token"})
            if reply.status_code != 200:
                log.warning("Google would not renew the sign-in (%s)", reply.status_code)
                raise ToolProblem("Google has signed the robot out. Run `deskbuddy google` again. If this happens every "
                                  "week, the Google app is still in Testing: publish it (see the guide).")
            data = reply.json()
            self._access, self._until = data["access_token"], time.monotonic() + data["expires_in"] - 120
        return {"Authorization": f"Bearer {self._access}"}

    async def google(self, method: str, path: str, **kwargs: Any) -> Any:
        reply = await self._kit.http.request(method, API + path, headers=await self._headers(), **kwargs)
        if reply.status_code >= 400:
            log.warning("calendar %s: %s", method, reply.status_code)
            raise ToolProblem(f"Google Calendar said no ({reply.status_code}).")
        return reply.json() if reply.content else {}

    def tidy(self, e: dict[str, Any], calendar: str) -> dict[str, Any]:
        tz = self._kit.cfg.tz
        all_day = "date" in e["start"]
        start, end = (datetime.fromisoformat(e[k]["date"]).replace(tzinfo=tz) if all_day
                      else datetime.fromisoformat(e[k]["dateTime"]).astimezone(tz) for k in ("start", "end"))
        return {"id": e["id"], "title": e.get("summary", "(no title)"), "where": e.get("location", ""),
                "start": start, "end": end, "all_day": all_day, "calendar": calendar, "read_only": False,
                "guests": [g.get("email", "") for g in e.get("attendees", []) if not g.get("self")]}

    async def _feed(self, name: str) -> Any:
        """The link is itself the key, so it never appears in a log or an error."""
        link = self._kit.secrets.get(self.cfg.feeds[name])
        if not link:
            raise ToolProblem(f"The calendar {name!r} has no link yet: put {self.cfg.feeds[name]}= in "
                              "secrets/calendar.env.")
        at, kept = self._kept.get(name, (0.0, None))
        if kept is not None and time.monotonic() - at < KEEP_SECONDS:
            return kept
        try:
            reply = await self._kit.http.get(link.replace("webcal://", "https://", 1), follow_redirects=True)
            reply.raise_for_status()
            if len(reply.content) > LARGEST:
                raise ValueError("too large")
            kept = await asyncio.to_thread(icalendar.Calendar.from_ical, reply.content)
        except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
            log.warning("the calendar %s could not be read: %s", name, type(exc).__name__)
            if kept is None:
                raise ToolProblem(f"The calendar {name!r} can't be read right now.") from None
        self._kept[name] = (time.monotonic(), kept)
        return kept

    async def _from_feed(self, name: str, start: datetime, end: datetime, search: str) -> list[dict[str, Any]]:
        found = await self._feed(name)
        tz = self._kit.cfg.tz

        def when(value: date | datetime) -> tuple[datetime, bool]:
            if not isinstance(value, datetime):
                return datetime(value.year, value.month, value.day, tzinfo=tz), True
            return (value.replace(tzinfo=tz) if value.tzinfo is None else value.astimezone(tz)), False

        out = []
        for e in await asyncio.to_thread(lambda: recurring_ical_events.of(found).between(start, end)):
            if str(e.get("STATUS", "")).upper() == "CANCELLED":
                continue
            begins, all_day = when(e["DTSTART"].dt)
            ends = when(e["DTEND"].dt)[0] if "DTEND" in e else begins + (
                e["DURATION"].dt if "DURATION" in e else timedelta(days=int(all_day)))
            title, where = str(e.get("SUMMARY", "(no title)")), str(e.get("LOCATION", ""))
            if search.lower() in f"{title} {where}".lower():
                out.append({"id": f"{name}:{e.get('UID', '')}", "title": title, "where": where, "start": begins,
                            "end": ends, "all_day": all_day, "calendar": name, "read_only": True, "guests": []})
        return out

    async def _from_google(self, start: datetime, end: datetime, search: str) -> list[dict[str, Any]]:
        found = []
        for calendar in self.cfg.calendar_ids:
            data = await self.google("GET", f"/calendars/{quote(calendar, safe='')}/events", params={
                "timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true",
                "orderBy": "startTime", "maxResults": "100", **({"q": search} if search else {})})
            found += [self.tidy(e, calendar) for e in data.get("items", []) if e.get("status") != "cancelled"]
        return found

    async def events(self, start: datetime, end: datetime, search: str = "") -> list[dict[str, Any]]:
        """From every calendar. One that can't be reached doesn't hide the others."""
        ways = [self._from_feed(name, start, end, search) for name in self.cfg.feeds]
        if self.signed_in or not self.cfg.feeds:
            ways.append(self._from_google(start, end, search))
        results = await asyncio.gather(*ways, return_exceptions=True)
        problems = [r for r in results if isinstance(r, BaseException)]
        for problem in problems:
            if len(problems) == len(results) or not isinstance(problem, ToolProblem | httpx.HTTPError):
                raise problem
            log.warning("one calendar is missing: %s", problem)
        return sorted((e for r in results if isinstance(r, list) for e in r), key=lambda e: e["start"])

    def lines(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        today = self._kit.now().date()
        return [{"id": e["id"], "title": e["title"], "day": day_name(e["start"].date(), today),
                 "time": "all day" if e["all_day"] else clock(e["start"]),
                 "until": "" if e["all_day"] else clock(e["end"]), "where": e["where"],
                 "start": e["start"].isoformat(), "all_day": e["all_day"], "guests": len(e["guests"]),
                 "read_only": e["read_only"]} for e in events]


def build(kit: Kit) -> MCPServer:
    server = new_server("calendar", "Reads and changes the person's calendar. Anything other people would be told "
                                    "about needs approval on the robot.")
    me = Calendars(kit)
    tz = kit.cfg.tz
    path = f"/calendars/{quote(me.cfg.calendar_ids[0], safe='')}/events"

    def span(start: str, end: str) -> tuple[datetime, datetime]:
        begins, ends = parse_local(start, tz), parse_local(end, tz)
        if ends <= begins:
            raise ToolProblem("The end must be after the start.")
        return begins, ends

    def times(begins: datetime, ends: datetime) -> dict[str, Any]:
        return {k: {"dateTime": v.replace(tzinfo=None).isoformat(), "timeZone": kit.cfg.you.timezone}
                for k, v in (("start", begins), ("end", ends))}

    async def existing(id_: str) -> dict[str, Any]:
        if id_.split(":", 1)[0] in me.cfg.feeds or not me.signed_in:
            raise ToolProblem("That calendar is read-only here. It has to be changed in its own app.")
        return me.tidy(await me.google("GET", f"{path}/{quote(id_, safe='')}"), me.cfg.calendar_ids[0])

    @server.tool(annotations=READS_OUTSIDE, structured_output=False)
    @plain_errors
    async def check_calendar(first_day: Day, last_day: Annotated[str, Field(
            description="YYYY-MM-DD, or empty for one day", max_length=10)] = "",
                             search: Annotated[str, Field(max_length=100)] = "") -> CallToolResult:
        """The calendar for a day or a range of days. Also shows it on the screen."""
        try:
            start = datetime.combine(date.fromisoformat(first_day), datetime.min.time(), tz)
            end = datetime.combine(date.fromisoformat(last_day or first_day), datetime.min.time(), tz)
        except ValueError:
            raise ToolProblem("Days must look like 2026-09-01.") from None
        events = me.lines(await me.events(start, end + timedelta(days=1), search))
        title = day_name(start.date(), kit.now().date()).capitalize() if not last_day else "Calendar"
        return answer(events or "Nothing on the calendar then.", view=("agenda", {"title": title, "events": events}),
                      outside="calendar entries, which other people can write" if events else "")

    @server.tool(annotations=READS_OUTSIDE, structured_output=False)
    @plain_errors
    async def find_free_time(day: Day, minutes: Annotated[int, Field(ge=5, le=600)],
                             earliest: Annotated[int, Field(ge=0, le=23)] = 8,
                             latest: Annotated[int, Field(ge=1, le=24)] = 21) -> CallToolResult:
        """Gaps in one day that are long enough, between two hours on the clock."""
        try:
            midnight = datetime.combine(date.fromisoformat(day), datetime.min.time(), tz)
        except ValueError:
            raise ToolProblem("The day must look like 2026-09-01.") from None
        at, end = midnight.replace(hour=earliest), midnight + timedelta(hours=latest)
        at = max(at, kit.now().replace(second=0, microsecond=0))
        gaps = []
        for e in [e for e in await me.events(midnight, midnight + timedelta(days=1)) if not e["all_day"]]:
            if e["start"] - at >= timedelta(minutes=minutes):
                gaps.append({"from": clock(at), "to": clock(min(e["start"], end)), "start": at.isoformat()})
            at = max(at, e["end"])
        if end - at >= timedelta(minutes=minutes):
            gaps.append({"from": clock(at), "to": clock(end), "start": at.isoformat()})
        return answer(gaps or "There is no gap that long.")

    @server.tool(annotations=CHANGES, structured_output=False)
    @plain_errors
    async def add_event(title: Annotated[str, Field(min_length=1, max_length=200)], start: LocalTime, end: LocalTime,
                        ctx: Context, where: Annotated[str, Field(max_length=200)] = "",
                        notes: Annotated[str, Field(max_length=4000)] = "",
                        invite: Annotated[list[str], Field(max_length=20, description="Email addresses")] = []  # noqa: B006
                        ) -> CallToolResult:
        """Put something on the calendar. Inviting people emails them, so the robot asks for a yes first."""
        begins, ends = span(start, end)
        clash = [e for e in await me.events(begins, ends) if not e["all_day"]]
        event = {"summary": title, "location": where, "description": notes, **times(begins, ends)}
        if invite:
            ask = kit.slip(ctx, "calendar.invite", {"title": title, "when": say_when(begins, kit.now()),
                                                    "start": begins.isoformat(), "end": ends.isoformat(),
                                                    "where": where, "guests": invite, "notes": notes})
            if ask:
                return ask
            event["attendees"] = [{"email": a} for a in invite]
        await me.google("POST", path, json=event, params={"sendUpdates": "all" if invite else "none"})
        new = {"id": "", "title": title, "where": where, "start": begins, "end": ends, "all_day": False,
               "guests": invite, "read_only": False}
        return answer(f"Added {title}, {say_when(begins, kit.now())}."
                      + (f" Heads up: it overlaps {clash[0]['title']}." if clash else ""),
                      view=("agenda", {"title": "Added", "events": me.lines([new])}))

    @server.tool(annotations=CHANGES, structured_output=False)
    @plain_errors
    async def move_event(id: str, start: LocalTime, end: LocalTime, ctx: Context) -> CallToolResult:
        """Change when an event happens, by its id from check_calendar."""
        begins, ends = span(start, end)
        old = await existing(id)
        if old["guests"]:
            ask = kit.slip(ctx, "calendar.change", {"title": old["title"], "when": say_when(begins, kit.now()),
                                                    "start": begins.isoformat(), "end": ends.isoformat(),
                                                    "guests": old["guests"], "event": id})
            if ask:
                return ask
        await me.google("PATCH", f"{path}/{quote(id, safe='')}", json=times(begins, ends),
                        params={"sendUpdates": "all" if old["guests"] else "none"})
        return answer(f"Moved {old['title']} to {say_when(begins, kit.now())}.")

    @server.tool(annotations=SENDS, structured_output=False)
    @plain_errors
    async def delete_event(id: str, ctx: Context) -> CallToolResult:
        """Take an event off the calendar. The robot asks for a yes first."""
        old = await existing(id)
        ask = kit.slip(ctx, "calendar.delete", {"title": old["title"], "when": say_when(old["start"], kit.now()),
                                                "guests": old["guests"], "event": id})
        if ask:
            return ask
        await me.google("DELETE", f"{path}/{quote(id, safe='')}",
                        params={"sendUpdates": "all" if old["guests"] else "none"})
        return answer(f"Deleted {old['title']}.")

    server.calendars = me  # type: ignore[attr-defined]
    return server
