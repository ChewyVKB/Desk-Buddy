"""The wide screen in a real browser: every card draws, and a finger can only approve on purpose."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
import uvicorn
from conftest import free_port, until

from deskbuddy.check import timings
from deskbuddy.edge.assemble import build
from deskbuddy.edge.screen import create
from deskbuddy.edge.sim import Room
from deskbuddy.protocol import Confirm, Verdict

playwright = pytest.importorskip("playwright.async_api")
LETTER = {"from": "sam@example.org", "to": ["prof@school.edu"], "subject": "Essay", "text": "Hello.\nSam"}
ORDER = {"shop": "Amazon", "total": 24.0,
         "items": [{"title": "USB-C cable", "quantity": 2, "limit": 12.0, "link": "https://www.amazon.com/s?k=cable"}]}


@pytest_asyncio.fixture
async def ui(cfg: Any, folders: Any) -> AsyncIterator[Any]:
    port, key = free_port(), "k" * 32
    robot = build(cfg, voice=False, pretend=True)
    server = uvicorn.Server(uvicorn.Config(create(robot, key=key, port=port, room=Room(robot)), host="127.0.0.1", port=port,
                                           log_level="error", timeout_graceful_shutdown=1))
    serving = asyncio.create_task(server.serve())
    await until(lambda: server.started, 10)
    async with playwright.async_playwright() as p:
        try:
            browser = await p.chromium.launch(channel="chrome")
        except playwright.Error:
            try:
                browser = await p.chromium.launch()
            except playwright.Error:
                pytest.skip("no Chrome or Chromium here")
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        page.broken = []
        page.on("pageerror", lambda e: page.broken.append(str(e)))
        await page.goto(f"http://127.0.0.1:{port}/#key={key}")
        await true(page, "window.buddy && window.buddy.face.frames > 5")
        page.robot, page.port, page.key = robot, port, key
        page.told = []
        real = robot.tell
        robot.tell = lambda m: (page.told.append(m), real(m))[1]
        yield page
        assert not page.broken
        await browser.close()
    server.should_exit = True
    await serving


async def true(page: Any, what: str) -> None:
    """The page's own rules forbid the usual way to wait, which needs eval. This asks from outside."""
    for _ in range(200):
        if await page.evaluate(what):
            return
        await asyncio.sleep(0.05)
    raise AssertionError(what)


def answers(page: Any) -> list[str]:
    return [m.answer for m in page.told if isinstance(m, Verdict)]


async def test_a_letter_needs_one_tap(ui):
    ui.robot.receive(Confirm(id="a", audience="mail", scope="mail.send", payload=LETTER))
    await ui.get_by_text("prof@school.edu").wait_for()
    await asyncio.sleep(0.9)
    await ui.get_by_role("button", name="Send", exact=True).click()
    await until(lambda: answers(ui) == ["yes"])
    token = next(m.token for m in ui.told if isinstance(m, Verdict))
    assert token
    await true(ui, "!document.querySelector('.sheet').classList.contains('up')")


async def test_an_order_needs_a_held_finger(ui):
    ui.robot.receive(Confirm(id="b", audience="shopping", scope="shop.checkout", payload=ORDER))
    button = ui.get_by_role("button", name="Hold to approve")
    await button.wait_for()
    await asyncio.sleep(0.9)
    await button.click()  # a tap isn't enough
    await asyncio.sleep(1.1)
    assert answers(ui) == []
    box = await button.bounding_box()
    await ui.mouse.move(box["x"] + 60, box["y"] + 40)
    await ui.mouse.down()
    await asyncio.sleep(1.1)
    await ui.mouse.up()
    await until(lambda: answers(ui) == ["yes"])


async def test_a_question_can_be_waved_away(ui):
    ui.robot.receive(Confirm(id="c", audience="mail", scope="mail.send", payload=LETTER))
    await ui.get_by_role("button", name="No", exact=True).click()
    await until(lambda: answers(ui) == ["no"])


def _cards() -> list[tuple[str, dict[str, Any]]]:
    quiz = {"title": "Biology", "number": 1, "total": 5, "question": "Which one makes ATP?", "why": "It does.",
            "choices": ["The nucleus", "Mitochondria", "Ribosomes", "Golgi"], "seconds": 30}
    return [
        ("card", {"title": "Deck", "front": "the key", "back": "la clé", "note": "feminine", "flipped": True,
                  "suggested": "good", "done": 1, "total": 9}),
        ("quiz", {**quiz, "picked": None, "answer": None}), ("quiz", {**quiz, "picked": 0, "answer": 1}),
        ("say", {"french": "Je voudrais un café.", "english": "I would like a coffee.", "score": 80, "number": 1,
                 "total": 3, "words": [["Je", "good"], ["voudrais", "close"], ["un", "good"], ["café.", "missed"]],
                 "hints": [["café", "Say the é."]]}),
        ("list", {"title": "Shopping", "empty": "Nothing", "items": [{"text": f"thing {i}", "id": str(i)}
                                                                     for i in range(14)]}),
        ("text", {"title": "Maths",
                  "text": "## Hello\n**bold** <img src=x onerror=alert(1)> $x^2$\n- one\n- two\n`code`"}),
        ("ask", {"title": "Claude asks: merge it?", "text": "All tests pass."}),
        ("cart", {"items": [{"id": 1, "title": "Cable", "quantity": 2, "limit": 12.0, "link": "x"}], "total": 24.0,
                  "left_today": 76.0, "shop": "Amazon"}),
        ("timer", {"seconds": 90, "label": "Tea"}),
        ("summary", {"title": "Done", "done": 9, "right": 8, "streak": 3, "note": ""}),
        ("agenda", {"title": "Today", "events": [{"title": "French", "day": "", "time": "9:30", "until": "10:20",
                                                  "where": "Hall 4", "all_day": False}]}),
        ("weather", {"place": "Chicago", "unit": "°F", "days": [],
                     "hours": [{"time": "12:00", "temperature": 41, "rain": 0}],
                     "now": {"temperature": 41, "feels_like": 34, "sky": "cloudy", "icon": "part", "wind": "9 mph"}}),
        ("photos", {"title": "x", "photos": [{"image": "data:,", "title": "A lighthouse", "credit": "A. Person"}]})]


async def test_every_card_draws_and_stays_on_the_glass(ui):
    for kind, data in _cards():
        await ui.evaluate("m => window.buddy.receive(m)", {"t": "view", "kind": kind, "data": data})
        await asyncio.sleep(0.75)
        if kind == "photos":
            assert await ui.evaluate("document.querySelector('.show').classList.contains('up')")
            continue
        # Every button lies on the sheet and is big enough for a finger: 7 mm, on a screen 121 mm wide.
        wrong = await ui.evaluate("""() => {
          const s = document.querySelector('.sheet').getBoundingClientRect(), mm = innerWidth / 121;
          return [...document.querySelectorAll('.sheet .page:not(.out) button, .sheet .grab')].filter((b) => {
            const r = b.getBoundingClientRect(), hidden = b.offsetParent === null;
            const out = r.left < s.left || r.right > s.right + 1 || r.top < s.top || r.bottom > s.bottom + 1;
            return !hidden && (out || Math.min(r.width, r.height) < 7 * mm);
          }).map((b) => b.textContent || b.ariaLabel); }""")
        assert wrong == [], kind
        spills = await ui.evaluate("""() => [...document.querySelectorAll('.sheet .page:not(.out) *')].filter((e) =>
            e.clientWidth && !e.closest('svg, .katex') && getComputedStyle(e).display !== 'inline'
            && e.scrollWidth > e.clientWidth + 2)
            .map((e) => e.className)""")
        assert spills == [], kind
    assert not await ui.evaluate("document.querySelector('.prose img') !== null")


async def test_the_face_stays_in_shape_at_any_speed(ui):
    """A slow frame must never throw the eyes out of shape."""
    worst = await ui.evaluate("""async () => {
        const { Face } = await import('/ui/face.js');
        const canvas = document.createElement('canvas');
        const face = new Face(canvas); let now = 1, most = 0;
        for (const dt of [1 / 60, 1 / 25, 0.05]) for (let i = 0; i < 300; i++) {
          now += dt; face.now = now;
          if (i % 40 === 0) face.feel(['nod', 'happy', 'perk', 'wink', 'curious', 'sad'][(i / 40) % 6]);
          if (i % 25 === 0) face.setMode(['idle', 'speaking', 'thinking', 'listening', 'sleeping'][(i / 25) % 5]);
          face.draw(now, dt);
          for (const eye of face.eyes) most = Math.max(most, Math.abs(eye.open.at), eye.is.w.at / 130, eye.is.h.at / 182);
        } return most; }""")
    assert 0.9 < worst < 1.35


async def test_a_picture_has_the_whole_glass(ui):
    for ratio, whole in (("1600x900", True), ("1500x1000", True), ("900x1600", False)):
        w, h = ratio.split("x")
        picture = f"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}'/>"
        await ui.evaluate("m => window.buddy.receive(m)", {"t": "view", "kind": "photos", "data": {
            "title": "x", "photos": [{"image": picture, "title": ratio, "credit": ""}]}})
        await true(ui, "document.querySelector('.media img')?.naturalWidth > 0")
        await asyncio.sleep(0.8)
        box = await ui.evaluate("""(({x, y, width, height}) => [x, y, width, height])(
          document.querySelector('.show').getBoundingClientRect())""")
        assert [round(v) for v in box] == [0, 0, 1280, 720]
        assert await ui.evaluate("document.querySelector('.show').classList.contains('fill')") is whole, ratio
    await ui.mouse.move(640, 200)
    await ui.mouse.down()
    await ui.mouse.move(640, 500)
    await ui.mouse.up()
    await true(ui, "!document.querySelector('.show').classList.contains('up')")  # a swipe down puts it away


async def test_the_status_line(ui):
    due = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
    await ui.evaluate("m => window.buddy.receive(m)", {"t": "status", "timers": [{"text": "", "due": due}]})
    await true(ui, "/^[45]:/.test(document.querySelector('.chip').textContent)")
    ui.robot.set_private(True)
    await ui.get_by_text("Microphones and camera are off").wait_for()


async def test_the_screen_counts_its_own_frames(ui, capsys):
    """`deskbuddy timings` is how the frames a second get checked on the real robot."""
    await until(lambda: ui.robot.frame_rates, 12)
    port = int(ui.url.split(":")[2].split("/")[0])
    cfg = ui.robot.cfg.model_copy(update={"robot": ui.robot.cfg.robot.model_copy(update={"port": port})})
    ui.robot.timings.append({"text": 0.4, "answer": 0.4, "sound": 1.2, "pause": 0.9})
    await asyncio.to_thread(timings, cfg)
    said = capsys.readouterr().out
    assert "2.1 s" in said and "frames a second" in said and min(ui.robot.frame_rates) > 10
