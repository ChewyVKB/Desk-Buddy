"""Timers, reminders, school work and lists."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Annotated, Any, Literal

from pydantic import Field

from ..problem import ToolProblem
from ..store import from_iso, iso, new_id, now_utc
from ..times import clock, day_name, next_repeat, parse_day, parse_local, say_length, say_when

if TYPE_CHECKING:
    from .app import Hub

LocalTime = Annotated[str, Field(description="Local date and time, ISO 8601, like 2026-09-01T15:30")]


class Planner:
    def __init__(self, hub: Hub) -> None:
        self.hub, self.store = hub, hub.store

    def add(self, kind: str, text: str, due: str, repeat: str = "") -> str:
        id_ = new_id()
        self.store.run("INSERT INTO reminders(id,kind,text,due,repeat,done,changed) VALUES(?,?,?,?,?,0,?)", id_, kind,
                       text, due, repeat, iso(now_utc()))
        self.hub.publish_status()
        return id_

    def finish(self, id_: str) -> int:
        done = self.store.run("UPDATE reminders SET done=1, changed=? WHERE id=? AND done=0", iso(now_utc()), id_)
        self.hub.publish_status()
        return done

    def waiting(self, kind: str = "") -> list[dict[str, Any]]:
        return self.store.all("SELECT * FROM reminders WHERE done=0 AND (?='' OR kind=?) ORDER BY due", kind, kind)

    async def tick(self) -> None:
        """Called every second. Rings whatever is due."""
        for row in self.store.all("SELECT * FROM reminders WHERE done=0 AND due<=? ORDER BY due", iso(now_utc())):
            due = from_iso(row["due"])
            again = next_repeat(due, row["repeat"], self.hub.cfg.tz, self.hub.now())
            if again:
                self.store.run("UPDATE reminders SET due=?, changed=? WHERE id=?", iso(again), iso(now_utc()), row["id"])
                self.hub.publish_status()
            else:
                self.finish(row["id"])
            late = (now_utc() - due).total_seconds()
            if row["kind"] == "timer":
                if late < 600:
                    words = f"Your {row['text']} timer is done." if row["text"] else "Time's up."
                    await self.hub.announce(words, title="Timer", chime=True, push=not self.hub.someone_here())
            else:
                extra = f" That was for {clock(due.astimezone(self.hub.cfg.tz))}; I was off then." if late > 900 else ""
                await self.hub.announce(f"A reminder: {row['text']}.{extra}", title="Reminder", chime=True, push=True)

    def add_item(self, name: str, text: str) -> None:
        self.store.run("INSERT INTO items(id,list,text,done,changed) VALUES(?,?,?,0,?)", new_id(), name.strip().lower(),
                       text.strip(), iso(now_utc()))

    def items(self, name: str) -> list[dict[str, Any]]:
        return self.store.all("SELECT id,text FROM items WHERE list=? AND done=0 ORDER BY changed, rowid", name.strip())

    def show_work(self, show: bool = True) -> list[dict[str, Any]]:
        today = self.hub.now().date()
        rows = self.store.all("SELECT id,title,course,due,notes FROM assignments WHERE done=0 "
                              "ORDER BY due IS NULL, due, id")
        for r in rows:
            if r["due"]:
                day = parse_day(r["due"])
                r["when"] = "overdue" if day < today else f"due {day_name(day, today)}"
        if show:
            self.hub.show("list", title="School work", empty="Nothing due", items=[
                {"text": r["title"], "detail": " · ".join(x for x in (r["course"], r.get("when", "")) if x)}
                for r in rows])
        return rows


def register(hub: Hub) -> Planner:
    me = Planner(hub)
    tool = hub.toolbox.tool
    store = hub.store

    @tool()
    def set_timer(minutes: Annotated[float, Field(gt=0, le=1440)], label: Annotated[str, Field(max_length=60)] = ""
                  ) -> str:
        """Start a countdown and show it. The label is what it's for ("pasta"), or empty."""
        me.add("timer", label.strip(), iso(now_utc() + timedelta(minutes=minutes)))
        hub.show("timer", seconds=round(minutes * 60), label=label.strip())
        return f"Timer set for {say_length(minutes * 60)}."

    @tool()
    def set_reminder(text: Annotated[str, Field(max_length=200, description="What to say, like: call the dentist")],
                     when: LocalTime, repeat: Literal["", "daily", "weekdays", "weekly"] = "") -> str:
        """Remind out loud and on the phone at a time."""
        due = parse_local(when, hub.cfg.tz)
        if due <= hub.now():
            raise ToolProblem(f"{when} has already passed. It is {hub.now():%Y-%m-%dT%H:%M} now.")
        me.add("reminder", text.strip().rstrip("."), iso(due), repeat)
        return f"Reminder set for {say_when(due, hub.now())}{', ' + repeat if repeat else ''}."

    @tool(private=True)
    def list_reminders() -> Any:
        """Timers and reminders still to come, with the ids that cancel_reminder needs."""
        return [{"id": r["id"], "kind": r["kind"], "text": r["text"], "repeat": r["repeat"],
                 "when": say_when(from_iso(r["due"]).astimezone(hub.cfg.tz), hub.now())} for r in me.waiting()] or "None."

    @tool()
    def cancel_reminder(id: str) -> str:
        """Cancel one timer or reminder."""
        return "Cancelled." if me.finish(id) else "There is no waiting reminder with that id."

    @tool(private=True)
    def add_assignment(title: Annotated[str, Field(max_length=200)], course: Annotated[str, Field(max_length=80)] = "",
                       due: Annotated[str, Field(description="YYYY-MM-DD")] = "",
                       notes: Annotated[str, Field(max_length=2000)] = "") -> str:
        """Keep track of homework, a project or an exam."""
        store.run("INSERT INTO assignments(title,course,due,notes) VALUES(?,?,?,?)", title, course,
                  parse_day(due).isoformat() if due else None, notes)
        return f"Added, due {day_name(parse_day(due), hub.now().date())}." if due else "Added, with no due date."

    @tool(private=True)
    def list_assignments() -> Any:
        """Open school work, soonest first. Shows it on the screen too."""
        return me.show_work() or "No open assignments."

    @tool(private=True)
    def finish_assignment(id: int) -> str:
        """Mark school work as done."""
        if store.run("UPDATE assignments SET done=1 WHERE id=? AND done=0", id):
            hub.feel("happy")
            return "Marked as done."
        return "There is no open assignment with that id."

    @tool()
    def add_to_list(items: Annotated[list[str], Field(min_length=1, max_length=30)], list_name: str = "shopping") -> str:
        """Add things to a named list (groceries, packing, ideas). To buy something from the shop, use add_to_cart."""
        for item in items:
            me.add_item(list_name, item)
        return f"Added {len(items)} to {list_name}."

    @tool()
    def show_list(list_name: str = "shopping") -> Any:
        """Read a list and show it on the screen."""
        return hub.show_list(list_name) or f"{list_name} is empty."

    @tool()
    def tick_off(ids: list[str]) -> str:
        """Cross things off a list, by the ids from show_list."""
        now = iso(now_utc())
        count = sum(store.run("UPDATE items SET done=1, changed=? WHERE id=? AND done=0", now, i) for i in ids)
        return f"Crossed off {count}."

    return me
