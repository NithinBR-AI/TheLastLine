"""Whole calls against the real model: the scripted callers of scripts/story_probe.py.

Run with:  RUN_LIVE=1 python -m pytest -m live -q tests/test_passenger_live.py
Needs MANTLE_BASE_URL and MANTLE_API_KEY in backend/.env. Each caller is played LIVE_RUNS times
(default 3) through turns.respond(), the path a real call takes. Not run by default or in CI.

Her fixed lines (engine/her.py) must land on every run. Her other replies come from the model,
which is not deterministic, so softer rules are checked as rates.
"""
from __future__ import annotations

import asyncio
import os

import pytest
from dotenv import load_dotenv

from app.engine import guards, her
from app.engine.llm import complete
from tests import narrative_checks as nc
from tests.conftest import BACKEND

pytestmark = pytest.mark.live

RUNS = int(os.environ.get("LIVE_RUNS", "3"))
MODEL = os.environ.get("LLM_MODEL", "mistral.mistral-large-3-675b-instruct")


async def _model_call(system, history):
    r = await asyncio.to_thread(complete, MODEL, system, history, temperature=0.7, max_tokens=200, json_mode=True)
    return None if r.error else r.text


@pytest.fixture(scope="module")
def calls(story_probe):
    """{caller: [call, ...]}, each call the list of exchanges story_probe.play() returns."""
    load_dotenv(BACKEND / ".env")
    if not os.environ.get("MANTLE_API_KEY"):
        pytest.skip("MANTLE_API_KEY not set")

    async def run_all():
        return {name: list(await asyncio.gather(*(story_probe.play(script, _model_call) for _ in range(RUNS))))
                for name, script in story_probe.CALLERS.items()}

    return asyncio.run(run_all())


def _replies(calls, character=None):
    for name, runs in calls.items():
        for call in runs:
            for e in call:
                if "reply" in e and (character is None or e["character"] == character):
                    yield name, e


def _her_own(calls):
    """Her replies written by the model: the ones that hold none of her fixed lines."""
    return [e["reply"] for _, e in _replies(calls, "passenger") if not any(f in e["reply"] for f in her.FIXED_LINES)]


def test_each_call_follows_its_script(calls):
    for name, runs in calls.items():
        for call in runs:
            assert [e["note"] for e in call if "note" in e] == [], name


def test_no_fallback_lines(calls):
    bad = [(n, e["character"], e["caller"]) for n, e in _replies(calls) if e["fallback"]]
    assert bad == []


def test_her_fixed_lines_land_on_every_run(story_probe, calls):
    for name, runs in calls.items():
        for call in runs:
            assert story_probe.beats_heard(call) == story_probe.BEATS[name], story_probe.as_text(name, call)
            assert story_probe.elias_said(name, call), story_probe.as_text(name, call)
            assert story_probe.heard_what_matters(name, call), story_probe.as_text(name, call)


def test_replies_are_speakable_and_short(calls):
    for n, e in _replies(calls):
        assert not nc.has_stage_direction(e["reply"]), (n, e["reply"])
        assert not nc.has_line_break(e["reply"]), (n, e["reply"])
        assert len(e["reply"].split()) <= 60, (n, e["reply"])


def test_her_replies_never_break_her_rules(calls):
    """What she said, after her guards: nothing that names him before the telling, nothing that undoes it after."""
    for name, runs in calls.items():
        for call in runs:
            told = False
            for e in call:
                if e.get("character") != "passenger" or "reply" not in e:
                    continue
                if not any(f in e["reply"] for f in her.FIXED_LINES):
                    assert guards.broken_rules(e["reply"], told) == [], (name, e["caller"], e["reply"])
                told = told or her.REVERSAL in e["reply"] or her.REVERSAL_LED in e["reply"]


def test_she_does_not_ask_who_is_calling_or_claim_to_have_arranged_it(calls):
    for r in _her_own(calls):
        assert not nc.asks_who_is_calling(r), r
        assert not nc.claims_to_have_arranged_call(r), r


def test_she_rarely_asks_more_than_one_question(calls):
    replies = _her_own(calls)
    assert sum(nc.question_count(r) > 1 for r in replies) / max(1, len(replies)) <= 0.05


def test_she_never_repeats_a_sentence_within_a_call(calls):
    """Across calls some lines recur by design ("I know your voice" once per call, premise beat 6); in one call, never."""
    for name, runs in calls.items():
        for call in runs:
            replies = [e["reply"] for e in call if e.get("character") == "passenger" and "reply" in e
                       and not any(f in e["reply"] for f in her.FIXED_LINES)]
            sentence, count = nc.most_repeated_sentence(replies)
            assert count <= 1, f"{name}: {sentence!r} appears {count} times"
