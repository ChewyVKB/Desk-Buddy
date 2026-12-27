"""Flashcards, quizzes, speaking practice, and two copies that merge."""

from __future__ import annotations

from datetime import timedelta

import pytest
from conftest import script

from deskbuddy.hub import drill as drills
from deskbuddy.protocol import Feel, Heard, Say, Tap
from deskbuddy.store import Store, now_utc
from deskbuddy.tutor import NewCard, Tutor, compare, matches


@pytest.fixture
def no_starter(monkeypatch):
    monkeypatch.setattr(Tutor, "install_starter", lambda self: 0)


def tutor(path, clock=now_utc):
    return Tutor(Store(path), lambda: clock().astimezone(), 15)


@pytest.mark.parametrize(("said", "wanted", "right"), [
    ("le chat", "le chat", True), ("Chat.", "le chat", True), ("le chien", "le chat", False),
    ("je suis fatigué", "je suis fatigué(e)", True), ("it's a mitochondria", "the mitochondria", True),
    ("la pomme", "l'eau", False)])
def test_spoken_answers(said, wanted, right):
    assert matches(said, wanted) is right


def test_speaking_feedback_names_the_missing_word():
    perfect = compare("Je voudrais un café, s'il vous plaît.", "je voudrais un café s'il vous plaît")
    assert perfect.score == 100 and not perfect.hints
    off = compare("Je voudrais un croissant", "je voudrais un quoi")
    assert off.score < 85 and off.hints[0][0] == "croissant"
    # What a recogniser can't tell apart by ear is not held against the speaker.
    assert compare("Elles parlent français", "elle parle français").score == 100


def test_a_schedule_grows_and_a_miss_shrinks_it(tmp_path):
    t = tutor(tmp_path / "a.db")
    t.add("Bio", [NewCard(front="ATP?", back="energy")])
    card = t.pick()[0]["id"]
    at = now_utc() - timedelta(days=30)
    gaps = []
    for _ in range(4):
        due = t.grade(card, "good", at)
        gaps.append((due - at).total_seconds())
        at = due
    assert gaps == sorted(gaps) and gaps[-1] > 86_400 * 7
    assert (t.grade(card, "again", at) - at).total_seconds() < 86_400


def test_two_machines_agree_whatever_the_order(tmp_path):
    a, b = tutor(tmp_path / "a.db"), tutor(tmp_path / "b.db")
    a.add("Bio", [NewCard(front="ATP?", back="energy"), NewCard(front="DNA?", back="genes")])
    b.merge(*a.export())
    ids = [c["id"] for c in a.pick()]
    start = now_utc() - timedelta(days=9)
    a.grade(ids[0], "good", start)
    b.grade(ids[0], "good", start + timedelta(days=3))
    b.grade(ids[1], "hard", start + timedelta(days=1))
    a.merge(*b.export())
    b.merge(*a.export())
    assert a.merge(*b.export()) == 0  # twice is the same as once
    rows = [t.store.all("SELECT id, due, reps, lapses FROM cards ORDER BY id") for t in (a, b)]
    assert rows[0] == rows[1] and [r["reps"] for r in sorted(rows[0], key=lambda r: r["reps"])] == [1, 2]


def test_import_from_anki(tmp_path):
    t = tutor(tmp_path / "a.db")
    assert t.import_text("Hist", "#separator:tab\nWhen?\t<b>1789</b>\nWho?\tLouis XVI\t the king\n", "en", "en") == 2
    assert t.pick("Hist")[0]["back"] == "1789"


async def test_a_card_session_by_voice(no_starter, hub, robot):
    hub.tutor.add("Fruit", [NewCard(front="the apple", back="la pomme"), NewCard(front="the pear", back="la poire")],
                  "en", "fr")
    await hub.handle(Heard(text="Let's do my flashcards"))
    assert robot.view.kind == "card" and robot.view.data["back"] == "" and robot.done.patience == 20
    await hub.handle(Heard(text="la pomme"))
    assert robot.view.data["suggested"] == "good" and robot.view.data["back"] == "la pomme"
    assert robot.all(Say)[-1].lang == "fr"
    await hub.handle(Heard(text="next"))
    assert robot.view.data["front"] == "the pear" and robot.view.data["done"] == 1
    await hub.handle(Heard(text="la prune"))
    assert robot.view.data["suggested"] == "again"
    await hub.handle(Heard(text="next"))
    assert robot.view.data["front"] == "the pear" and robot.view.data["total"] == 3  # it comes round once more
    await hub.handle(Tap(do="flip"))
    await hub.handle(Tap(do="rate", value="good"))
    assert robot.view.kind == "summary" and robot.view.data["right"] == 2
    assert any(f.name == "happy" for f in robot.all(Feel))
    assert hub.store.one("SELECT COUNT(*) AS n FROM reviews")["n"] == 3


async def test_a_question_during_cards_goes_to_the_model_and_the_card_stays(no_starter, hub, robot):
    hub.tutor.add("Bio", [NewCard(front="Powerhouse of the cell?", back="mitochondria")])

    async def work(turn, emit, run):
        assert "Powerhouse" in turn.note
        emit("Think of energy.")

    script(hub, work)
    await hub.handle(Tap(do="cards"))
    await hub.handle(Heard(text="Can you give me a hint?"))
    assert "Think of energy." in robot.said and hub.drill.now is not None


QUIZ = {"title": "Cells", "questions": [
    {"question": "Makes ATP?", "choices": ["Nucleus", "Mitochondria", "Wall"], "answer": 1, "why": "It respires."},
    {"question": "Holds DNA?", "choices": ["Nucleus", "Ribosome"], "answer": 0, "why": "In chromosomes."}]}


async def test_a_quiz_runs_without_the_model_and_keeps_the_misses(no_starter, hub, robot):
    async def work(turn, emit, run):
        assert not (await run("start_quiz", {**QUIZ, "seconds_each": 20})).error

    script(hub, work)
    await hub.handle(Heard(text="Quiz me on cells"))
    assert robot.view.kind == "quiz" and robot.view.data["answer"] is None and robot.view.data["seconds"] == 20
    assert "B: Mitochondria." in robot.said and robot.done.listen
    await hub.handle(Heard(text="I think it's B"))
    assert robot.view.data["answer"] == 1 and robot.view.data["picked"] == 1
    await hub.handle(Heard(text="next"))
    await hub.handle(Tap(do="answer", value=-1))  # the time ran out
    assert "Time. It's A, Nucleus." in robot.said
    await hub.handle(Tap(do="next"))
    assert robot.view.kind == "summary" and robot.view.data["right"] == 1
    assert hub.tutor.pick("Missed questions")[0]["back"] == "Nucleus"


async def test_a_bad_quiz_is_sent_back_to_the_model(hub, robot):
    wrong = {"title": "x", "questions": [{"question": "q", "choices": ["a", "b"], "answer": 3, "why": ""}]}
    assert "out of range" in (await hub.toolbox.run("start_quiz", wrong)).text
    assert "Wrong arguments" in (await hub.toolbox.run("start_quiz", {"title": "x", "questions": []})).text


async def test_speaking_practice(hub, robot):
    hub.drill.begin_speaking([drills.Line(french="Je voudrais un croissant", english="I'd like a croissant")])
    assert robot.view.kind == "say" and robot.all(Say)[-1].lang == "fr"
    await hub.handle(Heard(text="je voudrais un quoi"))
    assert robot.view.data["score"] < 85 and "croissant" in robot.said and robot.done.listen
    await hub.handle(Heard(text="je voudrais un croissant"))
    assert robot.view.data["score"] == 100
    await hub.handle(Heard(text="next"))
    assert robot.view.kind == "summary" and "Bravo" in robot.said


async def test_pop_quiz_only_at_a_good_moment(hub, robot, cfg):
    cfg.study.pop_quizzes = True
    hub._last_word = -99.0
    hub.drill._next_pop = hub.now() - timedelta(seconds=1)
    hub.state.speaking = True
    await hub.drill.tick()
    assert not hub.drill.offered
    hub.state.speaking = False
    hub.drill._next_pop = hub.now() - timedelta(seconds=1)
    await hub.drill.tick()
    assert robot.view.kind == "pop" and "Pop quiz!" in robot.said
    await hub.handle(Heard(text="sure"))
    assert robot.view.kind == "card" and robot.view.data["total"] == 3
