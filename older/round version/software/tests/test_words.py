"""Small things done with words: instant answers, notes, and what is remembered."""

from __future__ import annotations

import pytest

from deskbuddy.hub.memory import cut
from deskbuddy.hub.quick import length, number
from deskbuddy.protocol import Heard


@pytest.mark.parametrize(("text", "seconds"), [
    ("ten minutes", 600), ("25 minutes", 1500), ("an hour and a half", 5400), ("half an hour", 1800),
    ("two and a half minutes", 150), ("an hour and twenty minutes", 4800), ("forty-five seconds", 45),
    ("one minute and thirty seconds", 90), ("a minute", 60), ("half a minute", 30), ("a quarter of an hour", 900)])
def test_lengths(text, seconds):
    assert length(text) == seconds


@pytest.mark.parametrize("text", ["the pasta", "minutes", "ten bananas", "ten minutes tomorrow"])
def test_not_a_length(text):
    assert length(text) is None


def test_numbers():
    assert [number(t) for t in ("a hundred and ten", "ninety nine", "3.5", "lots")] == [110, 99, 3.5, None]


async def test_timers_by_name(hub, robot):
    await hub.handle(Heard(text="Could you set a 10 minute timer for the pasta, please?"))
    assert hub.planner.waiting("timer")[0]["text"] == "pasta"
    await hub.handle(Heard(text="How much time is left?"))
    assert "left on the pasta" in robot.said
    await hub.handle(Heard(text="Cancel the timer"))
    assert not hub.planner.waiting("timer")


async def test_notes_are_found_by_words_and_by_meaning(hub, robot, cfg, net):
    await hub.memory.learn("bio.md", "Mitochondria make ATP.\n\nLe pamplemousse est un fruit.")
    await hub.memory.learn("hist.md", "The Bastille fell in 1789.")
    assert (await hub.memory.search("When did the Bastille fall?"))[0]["source"] == "hist.md"
    assert (await hub.memory.search("pâmplemousse"))[0]["source"] == "bio.md"  # accents don't matter
    assert await hub.memory.learn("hist.md", "The Bastille fell in 1789.") == 0

    def vectors(request):
        import json

        texts = json.loads(request.content)["input"]
        return {"data": [{"index": i, "embedding": [1.0, 0.1] if "energy" in t or "ATP" in t else [0.1, 1.0]}
                         for i, t in enumerate(texts)]}

    net.answers["POST embed.test/v1/embeddings"] = vectors
    cfg.memory.embeddings_url = "http://embed.test/v1"
    await hub.memory.learn("bio.md", "Mitochondria make ATP for the cell.")
    await hub.memory.learn("hist.md", "The Bastille fell in July 1789.")
    assert (await hub.memory.search("energy"))[0]["source"] == "bio.md"


def test_pieces_overlap_and_lose_nothing():
    text = " ".join(f"Sentence number {n} is here." for n in range(200))
    pieces = cut(text)
    assert all(len(p) <= 900 for p in pieces) and all(f"number {n} " in " ".join(pieces) for n in range(200))


async def test_facts_reach_the_next_conversation(hub, robot):
    from conftest import script

    async def work(turn, emit, run):
        await run("remember", {"fact": "Sam's roommate is called Theo"})
        emit("Noted.")

    talks = script(hub, work)
    await hub.handle(Heard(text="My roommate is Theo, remember that"))
    hub.brain.new_conversation()
    await hub.handle(Heard(text="Who do I live with?"))
    assert "Theo" not in talks[0].setup.system and "Theo" in talks[1].setup.system
