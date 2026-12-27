"""Handing work to coding agents. The hub never runs commands itself: it asks the bridge on your work machine."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Annotated, Any, Literal

import httpx2 as httpx
from pydantic import Field

from ..config import Secrets
from ..problem import ToolProblem
from .approvals import declined
from .toolbox import Result

if TYPE_CHECKING:
    from .app import Hub

log = logging.getLogger(__name__)
NAMES = {"claude": "Claude Code", "codex": "Codex"}


class Agents:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.jobs: dict[str, dict[str, Any]] = {}

    async def call(self, method: str, path: str, **kwargs: Any) -> Any:
        key = Secrets("agents").get("BRIDGE_KEY")
        if not key:
            raise ToolProblem("The agent bridge isn't set up yet: it needs BRIDGE_KEY in secrets/agents.env.")
        try:
            reply = await self.hub.http.request(method, self.hub.cfg.agents.url.rstrip("/") + path, timeout=20,
                                                headers={"Authorization": f"Bearer {key}"}, **kwargs)
            data = reply.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ToolProblem("The agent bridge can't be reached. Is that machine on?") from exc
        if reply.status_code >= 400:
            raise ToolProblem(data.get("error", "The bridge said no."))
        return data

    async def follow(self, id_: str) -> None:
        wait, misses = 3.0, 0
        while True:
            await asyncio.sleep(wait)
            wait = min(20.0, wait * 1.3)
            try:
                job, misses = await self.call("GET", f"/jobs/{id_}"), 0
            except ToolProblem:
                misses += 1
                if misses < 30:
                    continue
                job = {**self.jobs[id_], "state": "lost", "result": "Contact with the bridge was lost."}
            self.jobs[id_] = job
            if job["state"] == "running":
                continue
            name = NAMES[job["agent"]]
            good = job["state"] == "done"
            if not self.hub.busy():
                self.hub.show("text", title=f"{name}: {job['project']}", text=job.get("result") or "(no report)")
            await self.hub.announce(f"{name} {'has finished' if good else 'stopped early'} in {job['project']}.",
                                    title=name, push=not self.hub.someone_here())
            return


def register(hub: Hub) -> Agents | None:
    if not hub.cfg.agents.url:
        return None
    me = Agents(hub)
    tool = hub.toolbox.tool

    @tool(private=True)
    async def list_agent_projects() -> Any:
        """The projects that Claude Code and Codex may work in, and what each allows."""
        return await me.call("GET", "/projects")

    @tool(private=True, guarded=True)
    async def ask_agent(agent: Literal["claude", "codex"], project: str, task: Annotated[str, Field(
            description="A complete brief: the goal, what to look at, what done looks like", min_length=8,
            max_length=8000)], may_edit: bool = False) -> str:
        """Give a coding or homelab task to Claude Code or Codex. It works in the background and the robot announces the
        result. It can only read, unless may_edit is true, which needs a finger on the screen."""
        slip = ""
        if may_edit:
            payload = {"agent": agent, "project": project, "task": task}
            verdict = await hub.ask("bridge", "agent.write", payload)
            if verdict.answer != "yes":
                return declined(verdict, "The task")
            slip = verdict.token
        job = await me.call("POST", "/jobs", json={"agent": agent, "project": project, "task": task,
                                                   "mode": "write" if may_edit else "read", "slip": slip})
        me.jobs[job["id"]] = job
        hub.spawn(me.follow(job["id"]))
        return f"Started as job {job['id']}. I'll say when it's finished."

    @tool(private=True)
    async def check_agent_jobs() -> Any:
        """The state and reports of recent agent jobs."""
        jobs = (await me.call("GET", "/jobs"))["jobs"]
        return Result("\n\n".join(f"{j['id']} {j['agent']} in {j['project']}: {j['state']}\n{str(j['result'])[:3000]}"
                                  for j in jobs) or "No jobs yet.", outside="coding agents' reports" if jobs else "")

    return me
