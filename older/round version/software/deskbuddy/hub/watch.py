"""Keeps half an eye on the calendar and the mail, and speaks up when something matters."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .app import Hub

log = logging.getLogger(__name__)


class Watch:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.events: list[dict[str, Any]] = []
        self._next_calendar = self._next_mail = datetime.min
        self._told: set[str] = set()

    def next_event(self) -> dict[str, Any] | None:
        now = self.hub.now()
        return next((e for e in self.events if not e["all_day"] and e["start"] > now), None)

    async def tick(self) -> None:
        now = datetime.now()
        cfg = self.hub.cfg.servers
        if cfg.calendar.enabled and now >= self._next_calendar:
            self._next_calendar = now + timedelta(minutes=5)
            await self._read_calendar()
        if cfg.mail.enabled and cfg.mail.announce == "important" and now >= self._next_mail:
            self._next_mail = now + timedelta(minutes=cfg.mail.check_minutes)
            await self._read_mail()
        await self._heads_up(cfg.calendar.heads_up_minutes)

    async def _read_calendar(self) -> None:
        today = self.hub.now().date()
        found = await self.hub.gateway.read("calendar", "check_calendar", {
            "first_day": today.isoformat(), "last_day": (today + timedelta(days=1)).isoformat()})
        if found is not None:
            self.events = [{**e, "start": datetime.fromisoformat(e["start"])} for e in found]
            self.hub.publish_status()

    async def _heads_up(self, minutes: int) -> None:
        now = self.hub.now()
        for e in self.events if minutes else []:
            left = (e["start"] - now).total_seconds() / 60
            key = f"{e['id']}@{e['start']}"
            if not e["all_day"] and 0 < left <= minutes and key not in self._told:
                self._told.add(key)
                where = f", at {e['where']}" if e["where"] and len(e["where"]) < 60 else ""
                await self.hub.announce(f"{e['title']} starts in {round(left)} minute{'s' * (round(left) != 1)}{where}.",
                                        title="Coming up", push=not self.hub.someone_here())

    async def _read_mail(self) -> None:
        last = self.hub.store.get("mail_seen")
        found = await self.hub.gateway.read("mail", "check_mail", {"unread_only": True, "limit": 15,
                                                                   "after_id": last or 0})
        if found is None:
            return
        if found:
            self.hub.store.put("mail_seen", max(m["id"] for m in found))
        elif last is None:
            self.hub.store.put("mail_seen", 0)
        if last is None:
            return  # the first look only learns where "new" begins
        for m in [m for m in found if m["rank"] == 0][:3]:
            await self.hub.announce(f"New mail from {m['from']}: {m['subject'][:120]}.", title="Mail")
