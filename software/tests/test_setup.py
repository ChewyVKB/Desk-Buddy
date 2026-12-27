"""Pairing, calibration, checks and the bridge to coding agents: what you touch while building it."""

from __future__ import annotations

import json
import math
import sys
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
import yaml

from deskbuddy import __main__ as cli
from deskbuddy import bridge as pb
from deskbuddy import check, pairing
from deskbuddy.approval import Checker, Signer, Used
from deskbuddy.config import Config, data_dir, keep, link_keys, load
from deskbuddy.config import Screen as ScreenSettings
from deskbuddy.edge import calibrate
from deskbuddy.edge import dynamixel as d
from deskbuddy.edge.board import Backlight, Shade

HERE = Path(__file__).parent.parent


# -- settings --------------------------------------------------------------------------------------


def test_the_example_settings_are_valid(folders):
    cfg = load(HERE / "config" / "buddy.example.yaml")
    assert cfg.hub.host == "0.0.0.0" and cfg.brain.others["home"].local and cfg.servers.shopping.per_order_usd == 60


def test_the_compose_file_only_uses_commands_that_exist():
    compose = yaml.safe_load((HERE / "deploy" / "hub" / "compose.yaml").read_text())
    for name in ("mail", "calendar"):
        what, server = compose["services"][name]["command"]
        args = cli._parser().parse_args([what, server])
        assert args.server == name
        assert not any("secrets" in v and name not in v for v in compose["services"][name]["volumes"])


def test_what_was_measured_wins_and_nonsense_is_never_written(folders):
    (folders / "config" / "buddy.yaml").write_text("robot: {neck: {pan_sign: 1, max_speed: 90}}\n")
    keep(robot={"neck": {"pan_sign": -1}})
    keep(robot={"ring": {"front": 9}})
    cfg = load()
    assert (cfg.robot.neck.pan_sign, cfg.robot.neck.max_speed, cfg.robot.ring.front) == (-1, 90, 9)
    with pytest.raises(ValueError):
        keep(robot={"neck": {"pan_limit": 400}})
    assert load().robot.neck.pan_limit == 150


# -- pairing ---------------------------------------------------------------------------------------


def test_pairing(folders, cfg, monkeypatch):
    signer = Signer.load(folders / "x" / "robot.key")
    monkeypatch.setenv("DESKBUDDY_DATA", str(folders / "hub"))
    line = pairing.on_the_hub(cfg, signer.public)
    hubs_key = link_keys()["robot"]
    assert pairing.robot_key() == signer.public
    monkeypatch.setenv("DESKBUDDY_DATA", str(folders / "robot"))
    assert link_keys()["robot"] != hubs_key
    pairing.accept(line)
    paired = load()
    assert link_keys()["robot"] == hubs_key and paired.hub.url == "https://buddy-hub.local:8790"
    assert "PRIVATE" not in Path(paired.hub.certificate).read_text()
    for bad in ("", "hello", line[:-40]):
        with pytest.raises(SystemExit):
            pairing.accept(bad)
    with pytest.raises(SystemExit):
        pairing.on_the_hub(cfg, "not a key")


# -- calibration -----------------------------------------------------------------------------------


class Servos:
    """Two servos on a bench. A person moves them by hand between questions."""

    def __init__(self, positions: dict[int, int], model: int = d.MODEL) -> None:
        self.raw, self.model = dict(positions), model
        self.kept: dict[tuple[int, Any], int] = {}
        self.offset = dict.fromkeys(positions, 0)

    def open(self, port: str, baud: int, echo: bool) -> Servos:
        self.baud = baud
        return self

    def close(self) -> None: ...

    def ping(self, servo: int) -> int | None:
        return self.model if servo in self.raw else None

    def read(self, servo: int, what: Any) -> int:
        assert what == d.PRESENT_POSITION
        return self.raw[servo] + self.offset[servo]

    def write(self, servo: int, what: Any, value: int) -> None:
        if what == calibrate.HOMING_OFFSET:
            self.offset[servo] = value
        elif what == d.TORQUE_ENABLE:
            self.stiff = bool(value)
        elif what == d.GOAL_POSITION and self.stiff:
            self.raw[servo] = value

    def keep(self, servo: int, what: Any, value: int) -> None:
        self.kept[servo, what] = value
        if what == d.ID:
            self.raw, self.offset = {value: self.raw[servo]}, {value: 0}


def test_calibrating_the_neck(folders, cfg, monkeypatch):
    servos = Servos({1: 1500, 2: 2300})
    monkeypatch.setattr(d.Bus, "open", servos.open)
    hands = iter([lambda: None, lambda: servos.raw.update({1: 1100}), lambda: servos.raw.update({2: 2600})])
    calibrate.neck(cfg, say=lambda _: None, ask=lambda _: next(hands)() or "")
    assert servos.offset == {1: 548, 2: -252}
    assert (load().robot.neck.pan_sign, load().robot.neck.tilt_sign) == (-1, 1)


def test_numbering_a_new_servo(folders, cfg, monkeypatch):
    servos = Servos({1: 700})
    monkeypatch.setattr(d.Bus, "open", servos.open)
    calibrate.new_servo(cfg, "tilt", say=lambda _: None)
    assert list(servos.raw) == [2] and servos.kept[2, d.BAUD] == d.BAUDS[1_000_000] and servos.baud == 1_000_000
    assert servos.raw[2] == d.MIDDLE and not servos.stiff  # left in the middle, and loose
    servos.raw = {1: 0, 2: 0}
    with pytest.raises(SystemExit, match="Connect only"):
        calibrate.new_servo(cfg, "pan", say=lambda _: None)


@pytest.mark.parametrize("nose, way", [(0, 1), (200, 1), (350, -1), (90, -1)])
def test_calibrating_the_ears(folders, cfg, monkeypatch, nose, way):
    """However the ring was mounted, a voice must come out at the angle where it really is."""
    where = [0]

    class Mics:
        n = 0

        def direction(self) -> tuple[int, bool]:
            self.n += 1
            return round(nose + way * where[0] + 6 * math.sin(self.n)) % 360, True

    answers = iter([0, 90])
    monkeypatch.setattr(calibrate.time, "sleep", lambda _: None)
    calibrate.ears(cfg, Mics(), say=lambda _: None, ask=lambda _: where.__setitem__(0, next(answers)) or "", seconds=0.02)
    found = load().robot.mic_board
    from deskbuddy.edge.attention import wrap
    for real in (0, 90, -120):
        heard = (nose + way * real) % 360
        assert abs(wrap(found.sign * heard + found.zero_offset - real)) < 4


@pytest.mark.parametrize("wide", [50, 66, 95])
def test_how_wide_the_camera_sees(wide):
    f = 0.5 / math.tan(math.radians(wide / 2))
    at = [f * math.tan(math.radians(a)) for a in (-9, 15)]  # a still face, before and after a 24 degree turn
    assert calibrate.field_of_view(*at, 24) == pytest.approx(wide, abs=0.1)
    with pytest.raises(SystemExit):
        calibrate.field_of_view(0.1, 0.1, 24)


# -- checks and the screen's lamp ------------------------------------------------------------------


def test_check_names_what_is_wrong(folders, cfg):
    said: list[str] = []
    cfg.robot.audio.enabled = cfg.robot.eyes.enabled = cfg.robot.pins.enabled = cfg.robot.ring.enabled = False
    cfg.robot.neck.port = "/dev/not-there"
    report = check.Report(said.append)
    check.robot(cfg, report)
    assert report.failed >= 2
    assert any(line.startswith("[ FAIL ] neck") and "chapter 8" in line for line in said)
    assert any(line.startswith("[  --  ] camera") for line in said)


def test_the_lamp_wakes_at_once_and_fades_slowly(tmp_path):
    lamp = tmp_path / "panel"
    lamp.mkdir()
    (lamp / "max_brightness").write_text("255\n")
    (lamp / "brightness").write_text("200\n")
    light = Backlight.find(tmp_path)
    assert light is not None
    seen = []
    for _ in range(10):
        light.towards(0.03)
        seen.append(int((lamp / "brightness").read_text()))
    assert seen == sorted(seen, reverse=True) and len(set(seen)) > 5 and seen[-1] == 8
    light.towards(0.85)
    assert int((lamp / "brightness").read_text()) == 217
    assert Backlight.find(tmp_path / "none") is None


def test_a_screen_without_a_lamp_gets_darker_and_goes_off():
    said: list[dict[str, Any]] = []
    switched: list[bool] = []
    shade = Shade(ScreenSettings(), said.append, lambda name, on: switched.append(on))
    for _ in range(12):
        shade.towards(0.03)
    time.sleep(0.05)
    levels = [m["level"] for m in said]
    assert levels == sorted(levels, reverse=True) and len(levels) > 5 and levels[-1] == 0.03
    assert switched == [False]
    shade.towards(0.85)
    time.sleep(0.05)
    assert switched == [False, True] and said[-1] == {"t": "light", "level": 0.85}
    never = Shade(ScreenSettings(off_when_asleep=False), said.append, lambda name, on: switched.append(on))
    for _ in range(12):
        never.towards(0.03)
    time.sleep(0.05)
    assert len(switched) == 2


def test_check_reads_the_power_and_the_screen(tmp_path, cfg):
    assert "never" in check._power("throttled=0x0")
    for bad in ("throttled=0x1", "throttled=0x50000"):
        with pytest.raises(RuntimeError, match="too low"):
            check._power(bad)
    with pytest.raises(RuntimeError, match="no HDMI-A-1"):
        check._screen(cfg, tmp_path)
    socket = tmp_path / "card1-HDMI-A-1"
    socket.mkdir()
    (socket / "status").write_text("connected\n")
    (socket / "modes").write_text("1440x2560\n1080x1920\n")
    assert check._screen(cfg, tmp_path) == "1440x2560 on HDMI-A-1"
    (socket / "modes").write_text("1024x768\n")
    with pytest.raises(RuntimeError, match="1024x768"):
        check._screen(cfg, tmp_path)


def test_the_installer_replaces_the_old_screen_and_keeps_one_line():
    deploy = Path(__file__).parent.parent / "deploy"
    text = (deploy / "install.sh").read_text(encoding="utf-8")
    assert "dtoverlay=vc4-kms-dsi" not in text and "1440x2560@50" in text and "sed -i '1s|" in text
    raw = (deploy / "buddy-1440x2560.bin").read_bytes()
    assert len(raw) % 128 == 0 and all(sum(raw[i:i + 128]) % 256 == 0 for i in range(0, len(raw), 128))


def test_full_volume_has_a_ceiling_and_can_be_measured(folders, cfg):
    played = []

    class Card:
        def play(self, samples, rate, stop, level, volume):
            played.append(volume())

        def close(self):
            pass

    answers = iter(["u", "u", "d", ""])
    calibrate.voice(cfg, lambda _: None, lambda _: next(answers), Card())
    assert played == [0.2, 0.25, 0.3, 0.25]
    assert load().robot.audio.loudest == 0.25


# -- the bridge ------------------------------------------------------------------------------------

AGENT = '''
import json, os, sys, time
args, task = sys.argv[1:], sys.stdin.read()
if "sleep" in task: time.sleep(60)
said = json.dumps({"args": args, "task": task, "cwd": os.getcwd(), "key": "BRIDGE_KEY" in os.environ})
if "-o" in args: open(args[args.index("-o") + 1], "w").write(said)
else: print(json.dumps({"result": said, "is_error": "fail" in task}))
'''


@pytest.fixture
def bridge(tmp_path: Path, signer: Signer, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("BRIDGE_KEY", "b" * 30)
    (tmp_path / "agent.py").write_text(AGENT)
    for name in ("docs", "site"):
        (tmp_path / name).mkdir()
    (tmp_path / "bridge.toml").write_text(
        f"[projects.docs]\npath = '{(tmp_path / 'docs').as_posix()}'\nagents = ['claude']\n"
        f"[projects.site]\npath = '{(tmp_path / 'site').as_posix()}'\nmode = 'write'\nminutes = 0.05\n"
        "claude_may_run = ['Bash(npm test:*)']\n")
    _, projects = pb.read_projects(tmp_path / "bridge.toml")
    made = pb.Bridge(projects, Checker("bridge", signer.public, Used(tmp_path / "used.db")))
    real = made.command
    made.program = lambda agent: agent  # type: ignore[method-assign]
    made.command = lambda *a: [sys.executable, str(tmp_path / "agent.py"), *real(*a)[1:]]  # type: ignore[method-assign]
    server = ThreadingHTTPServer(("127.0.0.1", 0), pb.handler(made, "b" * 30))
    Thread(target=server.serve_forever, daemon=True).start()
    yield made, f"http://127.0.0.1:{server.server_port}"
    made.stop_all()
    server.shutdown()


def ask(url: str, body: Any = None, key: str = "b" * 30, **headers: str) -> tuple[int, Any]:
    request = urllib.request.Request(url, None if body is None else json.dumps(body).encode(),
                                     {"Authorization": f"Bearer {key}", **headers})
    try:
        with urllib.request.urlopen(request, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


def finished(url: str, job: str) -> dict[str, Any]:
    for _ in range(400):
        _, got = ask(f"{url}/jobs/{job}")
        if got["state"] != "running":
            return got
        time.sleep(0.05)
    raise AssertionError("the job never ended")


def test_the_bridge(bridge: Any) -> None:
    _, url = bridge
    assert ask(f"{url}/projects", key="wrong")[0] == 401
    assert ask(f"{url}/projects", Origin="http://evil.example")[0] == 403
    assert [p["name"] for p in ask(f"{url}/projects")[1]["projects"]] == ["docs", "site"]
    base = {"agent": "claude", "project": "docs", "task": "--dangerously-skip-permissions; rm -rf /", "mode": "read"}
    for change, code in (({"project": "../etc"}, 404), ({"agent": "codex"}, 403), ({"mode": "write"}, 403),
                         ({"task": " "}, 400), ({"agent": "bash"}, 403), ({"mode": "root"}, 400), ({"task": 5}, 400)):
        assert ask(f"{url}/jobs", {**base, **change})[0] == code, change
    job = ask(f"{url}/jobs", base)[1]
    done = finished(url, job["id"])
    told = json.loads(done["result"])
    assert done["state"] == "done" and Path(told["cwd"]).name == "docs" and told["key"] is False
    assert told["task"] == base["task"] and base["task"] not in told["args"]  # the task is never an argument
    assert "--restricted" in told["args"] and told["args"][told["args"].index("--tools") + 1] == "Read,Grep,Glob"
    codex = json.loads(finished(url, ask(f"{url}/jobs", {"agent": "codex", "project": "site", "task": "hi there",
                                                         "mode": "read"})[1]["id"])["result"])
    assert codex["args"][:3] == ["exec", "--sandbox", "read-only"] and codex["args"][-1] == "-"
    assert finished(url, ask(f"{url}/jobs", {**base, "task": "please fail"})[1]["id"])["state"] == "failed"


def test_an_agent_only_edits_with_the_robots_signature(bridge: Any, signer: Signer) -> None:
    _, url = bridge
    job = {"agent": "claude", "project": "site", "task": "Fix the footer"}
    good = signer.sign("bridge", "agent.write", job, "touch")
    for slip in ("", "nonsense", signer.sign("bridge", "agent.write", {**job, "task": "Delete it all"}, "touch"),
                 signer.sign("mail", "agent.write", job, "touch")):
        status, said = ask(f"{url}/jobs", {**job, "mode": "write", "slip": slip})
        assert status == 403 and "Not started" in said["error"]
    done = finished(url, ask(f"{url}/jobs", {**job, "mode": "write", "slip": good})[1]["id"])
    args = json.loads(done["result"])["args"]
    assert "acceptEdits" in args and "Bash(npm test:*)" in args
    assert ask(f"{url}/jobs", {**job, "mode": "write", "slip": good})[0] == 403  # a slip works once


def test_the_bridge_stops_what_runs_too_long(bridge: Any) -> None:
    made, url = bridge
    first = ask(f"{url}/jobs", {"agent": "claude", "project": "site", "task": "sleep now", "mode": "read"})[1]["id"]
    late = finished(url, first)
    assert late["state"] == "failed" and "Stopped after 0.05 minutes" in late["result"]
    second = ask(f"{url}/jobs", {"agent": "claude", "project": "docs", "task": "sleep", "mode": "read"})[1]["id"]
    made.stop(second)
    assert finished(url, second)["state"] == "stopped"


# -- commands --------------------------------------------------------------------------------------


def test_commands(folders, capsys):
    (folders / "words.csv").write_text("the owl,le hibou,h aspiré\nthe key,la clé,\n", encoding="utf-8")
    assert cli.main(["import", str(folders / "words.csv"), "--deck", "Animals", "--back", "fr"]) == 0
    assert "2 new cards in 'Animals'" in capsys.readouterr().out
    assert cli.main(["keys"]) == 0
    assert link_keys()["agent"] in capsys.readouterr().out
    (folders / "config" / "buddy.yaml").write_text("robot: {colour: pink}\n")
    assert cli.main(["keys"]) == 2 and "colour" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main([])
    assert data_dir().exists() and isinstance(Config(), Config)
