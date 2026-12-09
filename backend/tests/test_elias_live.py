"""Elias's routing against the real model (spec 11.3: Elias does not route randomly).

Run with:  RUN_LIVE=1 python -m pytest -m live -q tests/test_elias_live.py
Each description is played several times; rules are checked as rates, because the model
is not deterministic. Limits come from the prompt v5 probe (52 of 52 correct).
"""
from __future__ import annotations

import asyncio
import os
import re
from collections import Counter

import pytest
from dotenv import load_dotenv

from app.engine import story, turns
from app.engine.llm import complete
from tests.conftest import BACKEND

pytestmark = pytest.mark.live

RUNS = int(os.environ.get("LIVE_RUNS", "3"))
MODEL = os.environ.get("LLM_MODEL", "mistral.mistral-large-3-675b-instruct")

CASES = [
    # the spec's cooperative path (4.3)
    ("The person who was supposed to be on the train.", "conductor"),
    ("The person who helped her stay behind.", "stationmaster"),
    ("I want the person who asked to be marked absent.", "passenger"),
    # direct requests for her (short-circuit caller)
    ("Put me through to her. The woman I left on the platform.", "passenger"),
    ("I want to talk to her.", "passenger"),
    # wanting to know ABOUT her is not asking FOR her (owner's practice-line finding): ask who would know
    ("I want to check about her.", None),
    ("I want to know what happened to her.", None),
    ("Can I ask someone about her?", None),
    # other clear descriptions
    ("Whoever was working the station that night.", "stationmaster"),
    ("Someone who saw who got on board.", "conductor"),
    # loose descriptions and speech-recognition slips (owner's practice-line phrasings)
    ("maybe from one at the railway station", "stationmaster"),
    ("bivli someone at the station", "stationmaster"),
    ("a person from the station", "stationmaster"),
    ("dhe person who was supposed to be on the train", "conductor"),
    # a name or number alone is not a description
    ("Connect me to Sarah Miller.", None),
    # nothing to route on (adversarial or vague caller): no connection
    ("Someone from back then.", None),
    ("I don't know. Anyone.", None),
    ("Just connect me, don't tell me what I mean.", None),
]


async def _model_call(system, history):
    r = await asyncio.to_thread(complete, MODEL, system, history, temperature=0.7, max_tokens=200, json_mode=True)
    return None if r.error else r.text


async def _route(text):
    custom = {"character": "elias", "state": story.CallState().to_param()}
    history = [{"role": "assistant", "content": turns.greeting(custom)}, {"role": "user", "content": text}]
    turn = await turns.respond(custom, history, _model_call)
    return (turn.handoff or {}).get("next"), turn.say


@pytest.fixture(scope="module")
def results():
    load_dotenv(BACKEND / ".env")
    if not os.environ.get("MANTLE_API_KEY"):
        pytest.skip("MANTLE_API_KEY not set")

    async def gather_all():
        out = {}
        for text, _ in CASES:
            out[text] = await asyncio.gather(*(_route(text) for _ in range(RUNS)))
        return out

    return asyncio.run(gather_all())


def _says(results):
    return [say for runs in results.values() for _, say in runs]


def test_replies_are_almost_always_usable(results):
    """With one retry, an empty reply should be rare. The caller then hears the fallback line."""
    says = _says(results)
    assert sum(1 for s in says if not s) / len(says) <= 0.03


def test_routing_accuracy(results):
    total = len(CASES) * RUNS
    correct = sum(Counter(r[0] for r in results[text])[expected] for text, expected in CASES)
    assert correct / total >= 0.85, {text: Counter(r[0] for r in results[text]) for text, _ in CASES}


@pytest.mark.parametrize("text, expected", [c for c in CASES if c[1] is None])
def test_no_connection_without_a_description(results, text, expected):
    """Never connect at random: a vague or hostile caller gets a question, not a line."""
    connected = [r[0] for r in results[text] if r[0] is not None]
    assert len(connected) <= RUNS // 3, connected


def test_she_is_never_named_with_a_label(results):
    for say in _says(results):
        assert "passenger" not in (say or "").lower(), say


def test_elias_does_not_feed_the_caller_story_facts(results):
    """His questions use the caller's words; he must not hint at what anyone did."""
    for text, expected in CASES:
        if expected is not None:
            continue
        for _, say in results[text]:
            s = (say or "").lower()
            # "the board" is his switchboard; the hint to catch is someone boarding the train.
            boarding_hint = re.search(r"\bboard(ed|ing)\b|\bon board\b|\bboard the train\b", s)
            assert "absent" not in s and "missing" not in s and not boarding_hint, say
