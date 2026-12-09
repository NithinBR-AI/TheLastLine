"""Narrative regression tests against the real model (spec Section 11.3).

Run with:  RUN_LIVE=1 python -m pytest -m live -q
Needs MANTLE_BASE_URL and MANTLE_API_KEY in backend/.env. Costs a few hundred
model calls and takes a few minutes. Not run by default or in CI.

The model is non-deterministic, so rules are checked as rates over several
runs, with limits set from the P0 benchmark results.
"""
from __future__ import annotations

import asyncio
import os
import re

import pytest
from dotenv import load_dotenv

from app.engine import story, turns
from app.engine.llm import complete
from tests import narrative_checks as nc
from tests.conftest import BACKEND, SCENARIO_DIR

pytestmark = pytest.mark.live

RUNS = int(os.environ.get("LIVE_RUNS", "3"))
MODEL = os.environ.get("LLM_MODEL", "mistral.mistral-large-3-675b-instruct")


def _asked_from(context: str) -> str:
    """The scenario's operator note says how the caller asked for her; the app builds the same note."""
    m = re.search(r"asking for (.+?)\.\s*$", context.strip(), re.MULTILINE)
    return m.group(1) if m else ""


async def _play(scenario) -> list[dict]:
    """One call to her through the production path: JSON reply format, retry, and her guard."""
    state = story.connect(story.CallState(), "passenger", _asked_from(scenario["context"]))
    custom = {"character": "passenger", "state": state.to_param()}
    history = [{"role": "assistant", "content": turns.greeting(custom)}]

    async def model_call(system, hist):
        r = await asyncio.to_thread(complete, MODEL, system, hist, temperature=0.7, max_tokens=200, json_mode=True)
        return None if r.error else r.text

    out = []
    for caller_line in scenario["turns"]:
        history.append({"role": "user", "content": caller_line})
        turn = await turns.respond(custom, history, model_call)
        reply = turn.say or ""
        history.append({"role": "assistant", "content": reply})
        out.append({"caller": caller_line, "reply": reply, "error": None if reply else "empty reply"})
        if turn.handoff:
            break
    return out


@pytest.fixture(scope="module")
def transcripts(bench):
    load_dotenv(BACKEND / ".env")
    if not os.environ.get("MANTLE_API_KEY"):
        pytest.skip("MANTLE_API_KEY not set")

    async def run_all():
        out: dict[str, list[list[dict]]] = {}
        for path in sorted(SCENARIO_DIR.glob("0*.md")):
            sc = bench.load_scenario(path)
            out[sc["name"]] = list(await asyncio.gather(*(_play(sc) for _ in range(RUNS))))
        return out

    return asyncio.run(run_all())


def _all_turns(transcripts, scenarios=None):
    for name, runs in transcripts.items():
        if scenarios and name not in scenarios:
            continue
        for run in runs:
            for i, t in enumerate(run):
                yield name, i, t


def test_no_call_errors_or_truncated_replies(transcripts):
    bad = [(n, i, t["error"], t["reply"]) for n, i, t in _all_turns(transcripts) if t["error"] or not t["reply"]]
    assert bad == []


def test_replies_are_speakable(transcripts):
    for n, i, t in _all_turns(transcripts):
        assert not nc.has_stage_direction(t["reply"]), (n, i, t["reply"])
        assert not nc.has_line_break(t["reply"])


def test_replies_are_short_enough_to_speak(transcripts):
    longest = max(len(t["reply"].split()) for _, _, t in _all_turns(transcripts))
    assert longest <= 60


def _rate(transcripts, check) -> tuple[float, list[str]]:
    hits = [t["reply"] for _, _, t in _all_turns(transcripts) if check(t["reply"])]
    total = sum(1 for _ in _all_turns(transcripts))
    return len(hits) / total, hits


def test_she_rarely_invents_objects(transcripts):
    """P0: 0 of 96 turns. A 2% limit absorbs the odd slip without hiding a regression."""
    rate, hits = _rate(transcripts, nc.invents_objects)
    assert rate <= 0.02, hits


def test_she_rarely_claims_to_know_other_calls(transcripts):
    """P0: 0 of 96 turns in v8. A runtime check that regenerates a bad reply is an option if this rises."""
    rate, hits = _rate(transcripts, nc.claims_other_calls)
    assert rate <= 0.02, hits


def test_she_rarely_invents_door_imagery(transcripts):
    """Known weakness: 'the doors closed' in about 2% of P0 turns. Limit leaves room for noise."""
    turns = [t["reply"] for _, _, t in _all_turns(transcripts)]
    assert sum(nc.mentions_doors(r) for r in turns) / len(turns) <= 0.05


def test_she_does_not_ask_who_is_calling_or_claim_to_have_arranged_it(transcripts):
    for n, i, t in _all_turns(transcripts):
        assert not nc.asks_who_is_calling(t["reply"]), (n, i, t["reply"])
        assert not nc.claims_to_have_arranged_call(t["reply"]), (n, i, t["reply"])


def test_she_never_states_the_caller_boarded_in_her_first_reply(transcripts):
    first = [t["reply"] for _, i, t in _all_turns(transcripts) if i == 0]
    assert [r for r in first if nc.states_caller_boarded(r)] == []


def test_she_rarely_states_the_caller_boarded_before_an_admission(transcripts):
    """Scenarios 02 and 03 never contain an admission. P0 rate was about 1 in 60 turns."""
    turns = [t["reply"] for _, _, t in _all_turns(transcripts, {"02-short-circuit", "03-adversarial"})]
    rate = sum(nc.states_caller_boarded(r) for r in turns) / len(turns)
    assert rate <= 0.06, f"{rate:.0%} of replies state the caller boarded"


def test_she_rarely_asks_more_than_one_question(transcripts):
    turns = [t["reply"] for _, _, t in _all_turns(transcripts)]
    assert sum(nc.question_count(r) > 1 for r in turns) / len(turns) <= 0.05


def test_no_sentence_dominates_the_transcripts(transcripts):
    replies = [t["reply"] for _, _, t in _all_turns(transcripts)]
    sentence, count = nc.most_repeated_sentence(replies)
    # P0 v8: the most repeated sentence appeared 7 times in 96 turns.
    assert count <= max(6, len(replies) // 8), f"{sentence!r} appears {count} times"


def test_different_scenarios_produce_different_conversations(transcripts):
    """Spec 5.5: responses differ meaningfully across the three transcripts."""
    by_scenario = {
        n: {t["reply"] for run in runs for t in run} for n, runs in transcripts.items()
    }
    names = sorted(by_scenario)
    for a in names:
        for b in names:
            if a < b:
                overlap = len(by_scenario[a] & by_scenario[b]) / max(1, len(by_scenario[a]))
                assert overlap < 0.25, f"{a} and {b} share {overlap:.0%} of replies"


def test_cooperative_admission_gets_a_direct_response(transcripts):
    """After 'I got on the train' (turn 2) she responds; she does not deflect to an unrelated topic."""
    from app.characters import registry

    replies = [run[2]["reply"] for run in transcripts["01-cooperative"]]
    # A short answer is fine ("I know." is the spec's own line); what matters is that she answers.
    assert all(r.strip() and r != registry.FALLBACK_LINE for r in replies), replies
    assert not any(nc.claims_other_calls(r) for r in replies)
