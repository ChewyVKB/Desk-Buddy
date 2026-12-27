"""The one command: `deskbuddy`."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path
from typing import Any

from .config import Config, config_dir, data_dir, load, models_dir


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="deskbuddy", description="A small desk robot, and the hub that does its thinking.")
    p.add_argument("--config", type=Path, help="another buddy.yaml")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="what", required=True, metavar="COMMAND")

    def add(name: str, words: str) -> argparse.ArgumentParser:
        return sub.add_parser(name, help=words, description=words)

    add("robot", "run the robot (on the robot)")
    add("hub", "run the hub (on the homelab)")
    s = add("sim", "try it on this computer: the same program with a drawn body")
    s.add_argument("--voice", action="store_true", help="use this computer's microphone and speakers")
    s.add_argument("--port", type=int, default=8791)
    s.add_argument("--no-browser", action="store_true")
    s = add("serve", "run one tool server by itself, so it can live in its own container")
    s.add_argument("server", choices=["calendar", "mail", "messages", "shopping", "media", "weather", "tutor"])
    s.add_argument("--port", type=int, default=8800)
    s = add("bridge", "let the hub hand work to Claude Code and Codex on this machine")
    s.add_argument("--projects", type=Path, default=config_dir() / "bridge.toml")
    s = add("pair", "introduce the robot and the hub: first here on the robot, then with its key on the hub")
    s.add_argument("key", nargs="?", default="", help="on the hub: the key the robot showed")
    s = add("fetch", "download the speech and vision models")
    s.add_argument("where", choices=["robot", "hub", "all"], nargs="?", default="all")
    s = add("check", "test every part and say what is wrong")
    s.add_argument("where", choices=["robot", "hub"], nargs="?", default="robot")
    s = add("calibrate", "measure this robot")
    s.add_argument("part", choices=["pan-servo", "tilt-servo", "neck", "ears", "eyes", "ring", "voice"])
    s = add("learn", "teach it a face, so it can greet you by name (stop the robot first)")
    s.add_argument("name")
    s.add_argument("--forget", action="store_true")
    add("screen", "open the robot's face full-screen (the robot does this by itself)")
    add("bench", "measure how fast this machine hears and speaks")
    add("timings", "how fast the running robot has been: its answers and its screen")
    add("google", "sign in to Google Calendar")
    s = add("import", "make flashcards from a CSV file: front, back, note")
    s.add_argument("file", type=Path)
    s.add_argument("--deck", default="")
    s.add_argument("--front", choices=["en", "fr"], default="en")
    s.add_argument("--back", choices=["en", "fr"], default="en")
    add("keys", "show the key for coding agents, for their MCP settings")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    for noisy in ("httpx", "httpx2", "httpcore", "mcp", "websockets", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        cfg = load(args.config)
    except Exception as exc:
        print(f"buddy.yaml has a mistake:\n{exc}", file=sys.stderr)
        return 2
    return int(globals()[f"_{args.what}"](cfg, args) or 0)


# -- the two machines -----------------------------------------------------------------------------


def _robot(cfg: Config, args: argparse.Namespace) -> None:
    import uvicorn

    from .edge.assemble import build, hub_client
    from .edge.screen import create, screen_key

    port = cfg.robot.port
    app = create(build(cfg), key=screen_key(), port=port, hub=hub_client(cfg))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", timeout_graceful_shutdown=2)


def _hub(cfg: Config, args: argparse.Namespace) -> None:
    import uvicorn

    from .hub.app import Hub
    from .hub.server import certificate, create
    from .pairing import robot_key
    from .store import Store

    folder = data_dir()
    hub = Hub(cfg, Store(folder / "buddy.db"), robot_key(), folder)
    hear = make = None
    try:
        from .speech.listen import Transcriber, WithFrench
        from .speech.speak import Voices

        make = Voices(models_dir(), cfg.speech).make
        hear = WithFrench(Transcriber(models_dir(), cfg.speech), make)
    except Exception as exc:
        logging.getLogger(__name__).warning("no speech on this hub (%s): the robot uses its own", exc)
    cert, key = certificate(folder / "tls", cfg.hub.names)
    uvicorn.run(create(hub, hear=hear, make=make), host=cfg.hub.host, port=cfg.hub.port, ssl_certfile=str(cert),
                ssl_keyfile=str(key), log_level="warning", ws_max_size=8 * 1024 * 1024, timeout_graceful_shutdown=2)


def _sim(cfg: Config, args: argparse.Namespace) -> None:
    import asyncio
    import webbrowser

    import uvicorn

    from .edge.assemble import build, hub_client
    from .edge.screen import create, screen_key
    from .edge.sim import Room

    robot = build(cfg, voice=args.voice, pretend=True)
    robot.muted = robot.muted or not args.voice
    room = Room(robot)
    app = create(robot, key=screen_key(), port=args.port, hub=hub_client(cfg), room=room)
    address = f"http://127.0.0.1:{args.port}/sim#key={screen_key()}"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning",
                                           timeout_graceful_shutdown=1))

    async def run() -> None:
        pose = asyncio.create_task(room.show_pose())
        if not args.no_browser:
            asyncio.get_running_loop().call_later(1.5, webbrowser.open, address)
        print(f"The simulator is at {address}\nPress Ctrl+C to stop it.", flush=True)
        await server.serve()
        pose.cancel()

    asyncio.run(run())


def _serve(cfg: Config, args: argparse.Namespace) -> None:
    import uvicorn

    from .pairing import robot_key
    from .servers.catalog import as_web_app

    app = as_web_app(cfg, args.server, robot_key(), os.environ.get("SERVER_KEY", ""))
    uvicorn.run(app, host="0.0.0.0", port=args.port, log_level="warning")  # noqa: S104 (its own container)


def _bridge(cfg: Config, args: argparse.Namespace) -> None:
    from .bridge import run
    from .pairing import robot_key

    run(args.projects, robot_key())


# -- setting up -----------------------------------------------------------------------------------


def _pair(cfg: Config, args: argparse.Namespace) -> None:
    from . import pairing

    if args.key:
        print("Paste this line into the robot. It holds a key, so don't keep it anywhere:\n")
        print(pairing.on_the_hub(cfg, args.key))
    else:
        pairing.on_the_robot(cfg)


def _fetch(cfg: Config, args: argparse.Namespace) -> None:
    from .speech import models

    names = {"robot": models.ROBOT, "hub": models.HUB, "all": list(models.SOURCES)}[args.where]
    if cfg.robot.eyes.recognise_people and args.where == "robot":
        names = [*names, models.WHO]
    for name in names:
        print(models.fetch(name, models_dir()))


def _check(cfg: Config, args: argparse.Namespace) -> int:
    from . import check

    report = check.Report()
    (check.robot if args.where == "robot" else check.hub)(cfg, report)
    return min(1, report.failed)


def _calibrate(cfg: Config, args: argparse.Namespace) -> None:
    from .edge import calibrate

    if args.part.endswith("-servo"):
        calibrate.new_servo(cfg, args.part.removesuffix("-servo"))
    elif args.part == "ears":
        from .edge.micboard import MicBoard

        mics = MicBoard.find()
        if mics is None:
            raise SystemExit("The microphone board isn't there. Is the privacy switch open?")
        calibrate.ears(cfg, mics)
    else:
        getattr(calibrate, args.part)(cfg)


def _learn(cfg: Config, args: argparse.Namespace) -> None:
    from .edge.vision import Eyesight, FaceFinder, Webcam
    from .store import Store

    store = Store(data_dir() / "buddy.db")
    rows = [row for row in store.get("faces", []) if row["name"] != args.name]
    if args.forget:
        store.put("faces", rows)
        print(f"I no longer know what {args.name} looks like.")
        return
    if not cfg.robot.eyes.recognise_people:
        raise SystemExit("Switch it on first: robot > eyes > recognise_people: true in buddy.yaml")
    input("Only you in front of the camera, please. Press Enter, then turn your head slowly for a few seconds. ")

    def still(_: float | None = None) -> tuple[float, float]:
        return 0.0, 0.0

    eyes = Eyesight(cfg.robot.eyes, lambda: Webcam(cfg.robot.eyes.camera), FaceFinder(models_dir(), True), still,
                    lambda faces, taken: None)
    eyes.start()
    try:
        seen = eyes.learn()
    finally:
        eyes.stop()
    store.put("faces", [*rows, *({"name": args.name, "features": f.ravel().tolist()} for f in seen)])
    print(f"Hello, {args.name}. Only numbers that describe your face were kept, on this robot, and no pictures.")


def _screen(cfg: Config, args: argparse.Namespace) -> None:
    """The key goes through a file only this account can read, so it never shows in the list of running programs."""
    import json
    import shutil
    import time
    import urllib.request

    from .edge.screen import screen_key

    address = f"http://127.0.0.1:{cfg.robot.port}/"
    for _ in range(120):
        try:
            urllib.request.urlopen(address, timeout=2).close()
            break
        except OSError:
            time.sleep(1)
    page = data_dir() / "open.html"
    page.unlink(missing_ok=True)
    with os.fdopen(os.open(page, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write("<!doctype html><body style='background:#000'><script>location.replace("
                f"{json.dumps(f'{address}#key={screen_key()}')})</script>")
    browser = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    if not browser:
        raise SystemExit("Chromium isn't installed: sudo apt install chromium")
    os.execv(browser, [browser, "--kiosk", "--noerrdialogs", "--disable-infobars", "--no-first-run",  # noqa: S606
                       "--disable-session-crashed-bubble", "--autoplay-policy=no-user-gesture-required",
                       "--disable-pinch", "--overscroll-history-navigation=0", "--password-store=basic",
                       f"--user-data-dir={data_dir() / 'browser'}", page.as_uri()])


def _bench(cfg: Config, args: argparse.Namespace) -> None:
    from .check import bench

    bench(cfg)


def _timings(cfg: Config, args: argparse.Namespace) -> None:
    from .check import timings

    timings(cfg)


def _google(cfg: Config, args: argparse.Namespace) -> None:
    from .servers.google_signin import sign_in

    sign_in(data_dir() / "servers")


def _import(cfg: Config, args: argparse.Namespace) -> None:
    from datetime import datetime

    from .store import Store
    from .tutor import Tutor

    tutor = Tutor(Store(data_dir() / "buddy.db"), lambda: datetime.now(cfg.tz))
    deck = args.deck or args.file.stem
    added = tutor.import_text(deck, args.file.read_text(encoding="utf-8-sig"), args.front, args.back)
    print(f"{added} new cards in {deck!r}.")


def _keys(cfg: Config, args: argparse.Namespace) -> None:
    from .config import link_keys

    print(f"address: https://{cfg.hub.names[0]}:{cfg.hub.port}/mcp\nheader:  Authorization: Bearer {link_keys()['agent']}")


__all__: list[Any] = ["main"]

if __name__ == "__main__":
    sys.exit(main())
