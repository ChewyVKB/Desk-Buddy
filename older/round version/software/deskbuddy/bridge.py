"""The bridge between the hub and the coding agents in the homelab: `deskbuddy bridge`.

It runs on the machine where Claude Code and Codex are installed and signed in. The hub sends it a task; it starts the
agent in one of the projects you listed and keeps the report.

What keeps it safe:
  * It only knows the projects in bridge.toml, and starts agents only there.
  * An agent may only read, unless the project says "write" and the robot signed a slip for exactly this task. The hub
    can't make such a slip, so a hub that was taken over still can't change your code.
  * The task goes to the agent through standard input. Nothing is ever run through a shell.
  * Every request needs the key.
"""

from __future__ import annotations

import contextlib
import hmac
import ipaddress
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .approval import Checker, NotApproved

log = logging.getLogger("bridge")
LONGEST_TASK = 20_000
LONGEST_REPORT = 20_000
AGENTS = ("claude", "codex")


@dataclass
class Project:
    name: str
    path: Path
    mode: str = "read"
    agents: tuple[str, ...] = AGENTS
    minutes: float = 30
    about: str = ""
    claude_may_run: tuple[str, ...] = ()


@dataclass
class Job:
    id: str
    agent: str
    project: str
    task: str
    mode: str
    state: str = "running"  # running, done, failed, stopped
    result: str = ""
    started: float = field(default_factory=time.time)
    ended: float | None = None

    def shown(self) -> dict[str, Any]:
        return {"id": self.id, "agent": self.agent, "project": self.project, "task": self.task[:300],
                "mode": self.mode, "state": self.state, "result": self.result,
                "seconds": round((self.ended or time.time()) - self.started)}


class Refused(Exception):
    def __init__(self, status: int, why: str) -> None:
        super().__init__(why)
        self.status = status


def read_projects(path: Path) -> tuple[dict[str, Any], dict[str, Project]]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    projects = {}
    for name, p in raw.get("projects", {}).items():
        folder = Path(p["path"]).expanduser().resolve()
        if not folder.is_dir():
            raise SystemExit(f"Project {name!r}: {folder} is not a folder.")
        if p.get("mode", "read") not in ("read", "write"):
            raise SystemExit(f"Project {name!r}: mode must be \"read\" or \"write\".")
        agents = tuple(p.get("agents", AGENTS))
        if set(agents) - set(AGENTS):
            raise SystemExit(f"Project {name!r}: agents can be {AGENTS}.")
        projects[name] = Project(name, folder, p.get("mode", "read"), agents, float(p.get("minutes", 30)),
                                 p.get("about", ""), tuple(p.get("claude_may_run", ())))
    if not projects:
        raise SystemExit(f"{path} lists no projects.")
    return raw.get("bridge", {}), projects


class Bridge:
    def __init__(self, projects: dict[str, Project], checker: Checker, at_once: int = 2,
                 commands: dict[str, str] | None = None) -> None:
        self.projects = projects
        self.checker = checker
        self.at_once = at_once
        self.commands = commands or {}
        self.jobs: dict[str, Job] = {}
        self._running: dict[str, subprocess.Popen[bytes]] = {}
        self._lock = threading.Lock()

    def program(self, agent: str) -> str:
        found = shutil.which(self.commands.get(agent, agent))
        if not found:
            raise Refused(409, f"{agent} is not installed on the bridge machine.")
        return found

    def command(self, job: Job, project: Project, report: Path) -> list[str]:
        program = self.program(job.agent)
        if job.agent == "codex":
            return [program, "exec", "--sandbox", "workspace-write" if job.mode == "write" else "read-only",
                    "-C", str(project.path), "--skip-git-repo-check", "--ephemeral", "-o", str(report), "-"]
        base = [program, "-p", "--output-format", "json", "--permission-prompts", "none", "--no-session-persistence"]
        if job.mode == "read":
            return [*base, "--restricted", "--strict-mcp-config", "--tools", "Read,Grep,Glob"]
        allowed = ["--allowedTools", ",".join(project.claude_may_run)] if project.claude_may_run else []
        return [*base, "--permission-mode", "acceptEdits", *allowed]

    def start(self, agent: str, name: str, task: str, mode: str, slip: str = "") -> Job:
        project = self.projects.get(name)
        if project is None:
            raise Refused(404, f"There is no project called {name!r}. There are: {', '.join(self.projects)}.")
        if agent not in project.agents:
            raise Refused(403, f"{agent!r} may not work in {name}.")
        if mode not in ("read", "write"):
            raise Refused(400, "The mode must be read or write.")
        if mode == "write" and project.mode != "write":
            raise Refused(403, f"{name} is read-only. Change its mode in bridge.toml to allow edits.")
        if not isinstance(task, str) or not task.strip() or len(task) > LONGEST_TASK:
            raise Refused(400, "The task is empty or too long.")
        if mode == "write":
            try:
                self.checker.check(slip, "agent.write", {"agent": agent, "project": name, "task": task})
            except NotApproved as exc:
                raise Refused(403, f"Not started: {exc}.") from exc
        with self._lock:
            running = [j for j in self.jobs.values() if j.state == "running"]
            if len(running) >= self.at_once:
                raise Refused(409, "Enough agents are busy already. Try again when one has finished.")
            if any(j.project == name and "write" in (j.mode, mode) for j in running):
                raise Refused(409, f"An agent is already working in {name}.")
            job = Job(uuid.uuid4().hex[:8], agent, name, task, mode)
            work = Path(tempfile.mkdtemp(prefix="deskbuddy-"))
            try:
                process = self._launch(job, project, work)
            except (OSError, Refused):
                shutil.rmtree(work, ignore_errors=True)
                raise
            self.jobs[job.id] = job
            self._running[job.id] = process
            for old in sorted((j for j in self.jobs.values() if j.state != "running"), key=lambda j: j.started)[:-30]:
                del self.jobs[old.id]
        threading.Thread(target=self._follow, args=(job, project, process, work), daemon=True).start()
        log.info("job %s: %s in %s (%s)", job.id, agent, name, mode)
        return job

    def _launch(self, job: Job, project: Project, work: Path) -> subprocess.Popen[bytes]:
        task = work / "task"
        task.write_text(job.task, encoding="utf-8")
        hidden = {"BRIDGE_KEY"}
        own_group: dict[str, Any] = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                                     else {"start_new_session": True})
        with task.open("rb") as asked, (work / "out").open("wb") as out, (work / "err").open("wb") as err:
            return subprocess.Popen(self.command(job, project, work / "report"), cwd=project.path, stdin=asked,
                                    stdout=out, stderr=err,
                                    env={k: v for k, v in os.environ.items() if k not in hidden}, **own_group)

    def _follow(self, job: Job, project: Project, process: subprocess.Popen[bytes], work: Path) -> None:
        late = False
        try:
            process.wait(project.minutes * 60)
        except subprocess.TimeoutExpired:
            late = True
            self._end(process)
        job.result, good = self._report(job, process.returncode, work)
        if late:
            job.result = f"Stopped after {project.minutes:g} minutes.\n\n{job.result}".strip()
        if job.state == "running":
            job.state = "done" if good and not late else "failed"
        job.ended = time.time()
        with self._lock:
            self._running.pop(job.id, None)
        shutil.rmtree(work, ignore_errors=True)
        log.info("job %s: %s after %d s", job.id, job.state, job.ended - job.started)

    @staticmethod
    def _report(job: Job, code: int | None, work: Path) -> tuple[str, bool]:
        def text(name: str) -> str:
            path = work / name
            return path.read_text(encoding="utf-8", errors="replace").strip() if path.exists() else ""

        good = code == 0
        if job.agent == "codex":
            words = text("report")
        else:
            words = ""
            with contextlib.suppress(ValueError, AttributeError):
                answer = json.loads(text("out"))
                words = str(answer.get("result") or "")
                good = good and not answer.get("is_error")
        if not words:
            words, good = f"There was no report.\n{(text('err') or text('out'))[-1500:]}".strip(), False
        return words[:LONGEST_REPORT], good

    @staticmethod
    def _end(process: subprocess.Popen[bytes]) -> None:
        """Stop the agent and everything it started."""
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
        else:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, sig)
                with contextlib.suppress(subprocess.TimeoutExpired):
                    process.wait(8)
                    break
        process.wait()

    def stop(self, job_id: str) -> Job:
        with self._lock:
            job, process = self.jobs.get(job_id), self._running.get(job_id)
        if job is None:
            raise Refused(404, "There is no such job.")
        if process is not None and job.state == "running":
            job.state = "stopped"
            self._end(process)
        return job

    def stop_all(self) -> None:
        for job_id in list(self._running):
            self.stop(job_id)


def handler(bridge: Bridge, key: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "deskbuddy-bridge"
        sys_version = ""
        timeout = 20

        def _send(self, status: int, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _do(self, method: str) -> None:
            try:
                given = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
                if not hmac.compare_digest(given.encode(), key.encode()):
                    raise Refused(401, "The bridge needs its key.")
                if self.headers.get("Origin"):
                    raise Refused(403, "Web pages may not use the bridge.")
                self._send(200, self._answer(method, self.path.strip("/").split("/")))
            except Refused as no:
                self._send(no.status, {"error": str(no)})
            except (ValueError, TypeError, KeyError):
                self._send(400, {"error": "That request made no sense."})
            except Exception:
                log.exception("a request failed")
                self._send(500, {"error": "The bridge stumbled. Its log says why."})

        def _answer(self, method: str, parts: list[str]) -> dict[str, Any]:
            if (method, parts) == ("GET", ["projects"]):
                return {"projects": [{"name": p.name, "about": p.about, "mode": p.mode, "agents": list(p.agents)}
                                     for p in bridge.projects.values()]}
            if parts[0] == "jobs":
                if method == "GET" and len(parts) == 1:
                    newest = sorted(bridge.jobs.values(), key=lambda j: -j.started)[:10]
                    return {"jobs": [j.shown() for j in newest]}
                if method == "POST" and len(parts) == 1:
                    size = int(self.headers.get("Content-Length") or 0)
                    if not 0 < size < 100_000:
                        raise Refused(413, "That request is too big.")
                    asked = json.loads(self.rfile.read(size))
                    return bridge.start(asked["agent"], asked["project"], asked["task"],
                                        asked.get("mode", "read"), str(asked.get("slip", ""))).shown()
                if len(parts) == 2:
                    if method == "DELETE":
                        return bridge.stop(parts[1]).shown()
                    if method == "GET" and parts[1] in bridge.jobs:
                        return bridge.jobs[parts[1]].shown()
            raise Refused(404, "There is nothing here.")

        def do_GET(self) -> None:
            self._do("GET")

        def do_POST(self) -> None:
            self._do("POST")

        def do_DELETE(self) -> None:
            self._do("DELETE")

        def log_message(self, form: str, *args: Any) -> None:
            log.debug(form, *args)

    return Handler


def run(config: Path, public_key: str) -> None:
    key = os.environ.get("BRIDGE_KEY", "").strip()
    if len(key) < 24:
        raise SystemExit("Set BRIDGE_KEY to a long random value, for example from: openssl rand -hex 24")
    settings, projects = read_projects(config)
    host, port = settings.get("host", "127.0.0.1"), int(settings.get("port", 8799))
    ipaddress.ip_address(host)
    bridge = Bridge(projects, Checker("bridge", settings.get("robot_key", public_key)), int(settings.get("at_once", 2)),
                    settings.get("commands"))
    for agent in AGENTS:
        log.info("%s: %s", agent, shutil.which(bridge.commands.get(agent, agent)) or "not installed")
    server = ThreadingHTTPServer((host, port), handler(bridge, key))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    log.info("ready on %s:%d with %d projects", host, port, len(projects))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.stop_all()
