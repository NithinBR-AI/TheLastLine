"""The scripted callers (scripts/story_probe.py), played offline with a stub model.

The stub routes Elias where each script asks and lets witnesses hang up on goodbye, so these tests
check the scripts themselves and the fixed lines the engine owns; tests/test_passenger_live.py
plays the same callers on the real model.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from app.characters import protocol


def stub_for(script):
    """Elias connects on the last line of each of his visits, to the next character in the script."""
    routes = {}
    for i, (who, lines) in enumerate(script):
        if who == "elias":
            routes[lines[-1]] = script[i + 1][0] if i + 1 < len(script) else None

    async def model_call(system, history):
        line = history[-1]["content"]
        if protocol.OPERATOR_FORMAT in system:
            if line not in routes:
                say = "There is no line to him." if ("man" in line or "window" in line) else "Go on."
                return json.dumps({"say": say, "connect": None, "end_call": False})
            to = routes[line]
            return json.dumps({"say": "Connecting you.", "connect": to, "end_call": to is None})
        if protocol.PASSENGER_FORMAT in system:
            return json.dumps({"say": "I'm here.", "hang_up": False, "he_said_it": False})
        return json.dumps({"say": "She never boarded. One man stood at the window. He got on the train.",
                           "hang_up": line in {"Goodbye.", "Bye."}})

    return model_call


@pytest.fixture(scope="module")
def calls(story_probe):
    return {name: asyncio.run(story_probe.play(script, stub_for(script)))
            for name, script in story_probe.CALLERS.items()}


def test_every_caller_has_expected_beats(story_probe):
    assert set(story_probe.BEATS) == set(story_probe.CALLERS)


def test_each_script_is_followed_to_the_end_of_the_call(story_probe, calls):
    for name, call in calls.items():
        assert [e["note"] for e in call if "note" in e] == [], name
        assert call[-1]["handoff"]["next"] is None, f"{name}: the call should end with Elias"


def test_each_caller_hears_her_fixed_lines_in_order(story_probe, calls):
    for name, call in calls.items():
        assert story_probe.beats_heard(call) == story_probe.BEATS[name], name


def test_failures_names_the_callers_whose_beats_were_wrong(story_probe, calls):
    good = list(calls.items())
    assert story_probe.failures(good) == []
    missing_reversal = [e for e in calls["guesses"] if story_probe.her.REVERSAL not in e.get("reply", "")]
    strayed = calls["her_first"] + [{"note": "expected elias, got passenger"}]
    assert story_probe.failures([("guesses", missing_reversal), ("her_first", strayed)]) == ["guesses", "her_first"]


def test_the_written_transcript_says_whether_the_beats_landed(story_probe, calls):
    text = story_probe.as_text("guesses", calls["guesses"])
    assert text.startswith("## guesses") and "You: Was it me?" in text
    assert text.endswith("Fixed lines as expected: yes")


def test_the_never_asks_ending_is_elias_saying_she_was_never_asked_for(story_probe, calls):
    assert story_probe.elias_said("never_asks", calls["never_asks"])
    without = [e for e in calls["never_asks"] if "You never did ask for her." not in e.get("greeting", "")]
    assert story_probe.failures([("never_asks", without)]) == ["never_asks"]


def test_the_misheard_checks_catch_a_missing_clue_and_a_wrong_answer(story_probe, calls):
    call = calls["misheard"]
    assert story_probe.heard_what_matters("misheard", call)
    no_window = [{**e, "reply": e["reply"].replace("window", "door")} if "reply" in e else e for e in call]
    assert not story_probe.heard_what_matters("misheard", no_window)
    wrong = [{**e, "reply": "There is no line to him."} if e.get("caller") == "Someone who walked on a plane that night."
             else e for e in call]
    assert not story_probe.heard_what_matters("misheard", wrong)


def test_her_garbled_lines_never_fire_the_reversal(story_probe, calls):
    assert her_reversal_not_in(calls["her_misheard"], story_probe)


def her_reversal_not_in(call, story_probe):
    return not any(story_probe.her.REVERSAL in e.get("reply", "") or story_probe.her.REVERSAL_LED in e.get("reply", "")
                   for e in call)


def test_a_caller_who_leaves_with_lines_free_ends_the_call(calls):
    last = calls["leaves_early"][-1]
    assert last["caller"] == "No, that's all, goodbye." and last["handoff"]["next"] is None
