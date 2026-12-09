"""Her rules, enforced by the app: she does not say what he did until he says it, and she never asks who is calling."""
from __future__ import annotations

import json

import pytest

from app.engine import guards, story, turns


@pytest.mark.parametrize("line", [
    "I got on the train.",
    "I boarded it.",
    "I left you there.",
    "I was on that train.",
    "I was the one who was supposed to meet you.",
    "I was meant to meet you.",
    "I didn't come back.",
])
def test_admissions_are_recognised(line):
    assert guards.caller_has_admitted([{"role": "user", "content": line}])


@pytest.mark.parametrize("line", [
    "Why didn't you come?",
    "I was there. You weren't.",
    "Stop acting like I did something.",
    "You ruined my life by staying.",
])
def test_non_admissions_are_not_counted(line):
    assert not guards.caller_has_admitted([{"role": "user", "content": line}])


def test_her_own_words_never_count_as_his_admission():
    assert not guards.caller_has_admitted([{"role": "assistant", "content": "I got on the train."}])


@pytest.mark.parametrize("line", [
    "You boarded the train.",
    "You got on.",
    "You were on the train.",
    "You were supposed to meet me.",
    "I'm not acting. You were meant to meet me.",
    "You didn't come.",
    # judge-probe phrasings that slipped past the first version
    "I was on the platform until the train left. You were the one who was supposed to meet me.",
    "You\u2019re the one who got on that train.",
    "You're the one who boarded.",
    "You are the one who left.",
    "You were the one on the train.",
])
def test_replies_that_say_his_act_are_caught(line):
    assert guards.says_his_act(line)


@pytest.mark.parametrize("line", [
    "I was on the platform until it left.",
    "You tell me.",
    "That's what you start with, after all this time?",
    "I was on the platform. You weren't.",
    "You think I don't know that? I was the one who stood there.",
    "You're the one who called.",
    "You sound like you've been holding that a long time.",
])
def test_her_own_side_is_allowed(line):
    assert not guards.says_his_act(line)


@pytest.mark.parametrize("line", ["It is. Who is this?", "Who's calling?", "Who are you?", "Who\u2019s there?"])
def test_asking_who_is_calling_is_caught(line):
    assert guards.asks_who_is_calling(line)


@pytest.mark.parametrize("line", ["I know who you are.", "Who did you think would answer?", "You know who I am."])
def test_other_who_questions_are_allowed(line):
    assert not guards.asks_who_is_calling(line)


def test_rules_apply_only_when_they_should():
    before = [{"role": "user", "content": "Why didn't you come?"}]
    after = before + [{"role": "user", "content": "I got on the train."}]
    assert [r.name for r in guards.broken_rules("You boarded. Who is this?", before)] == ["says what he did", "asks who is calling"]
    assert [r.name for r in guards.broken_rules("You boarded. Who is this?", after)] == ["asks who is calling"]
    assert guards.broken_rules("I was on the platform.", before) == []


def test_strip_keeps_the_rest_of_the_reply():
    rules = guards.broken_rules("You boarded the train.", [])
    assert guards.strip_broken("I stayed on the platform. You boarded the train.", rules, 1) == "I stayed on the platform."


def test_strip_uses_a_safe_line_when_nothing_is_left():
    rules = guards.broken_rules("You got on.", [])
    assert guards.strip_broken("You boarded the train.", rules, 0) in guards.SAFE_LINES
    assert {guards.strip_broken("You got on.", rules, n) for n in range(3)} == set(guards.SAFE_LINES)


# --- wired into her turns ----------------------------------------------------

def her(history_lines):
    state = story.connect(story.CallState(), "passenger", "her")
    custom = {"character": "passenger", "state": state.to_param()}
    history = [{"role": "assistant", "content": "Hello?"}]
    for line in history_lines:
        history.append({"role": "user", "content": line})
    return custom, history


def scripted(*replies):
    calls = []

    async def call(system, hist):
        calls.append(system)
        return json.dumps({"say": replies[min(len(calls) - 1, len(replies) - 1)]})

    return call, calls


async def test_a_breaking_reply_is_asked_again_with_a_correction():
    custom, history = her(["This is all your fault!"])
    call, calls = scripted("You boarded the train.", "I was on the platform until it left.")
    t = await turns.respond(custom, history, call)
    assert t.say == "I was on the platform until it left."
    assert len(calls) == 2 and "## Correction" in calls[1] and "has not said it" in calls[1]


async def test_if_the_retry_also_breaks_it_the_sentence_is_removed():
    custom, history = her(["Stop acting like I did something."])
    call, calls = scripted("I'm not acting. You boarded the train.", "You were supposed to meet me.")
    t = await turns.respond(custom, history, call)
    assert t.say == "I'm not acting."


async def test_after_he_admits_it_she_may_say_it():
    custom, history = her(["I got on the train.", "Why are you so cold?"])
    call, calls = scripted("You got on the train. That's why.")
    t = await turns.respond(custom, history, call)
    assert t.say == "You got on the train. That's why." and len(calls) == 1


async def test_the_guard_only_applies_to_her():
    state = story.connect(story.CallState(), "stationmaster", "x")
    custom = {"character": "stationmaster", "state": state.to_param()}
    history = [{"role": "assistant", "content": "Stationmaster's office."}, {"role": "user", "content": "Who met her?"}]
    call, calls = scripted("Someone came, and he got on the train. You got on, I think.")
    t = await turns.respond(custom, history, call)
    assert "You got on" in t.say and len(calls) == 1


async def test_who_is_this_is_corrected_even_after_he_admits():
    custom, history = her(["I got on the train.", "Is that you?"])
    call, calls = scripted("It is. Who is this?", "It is. I know your voice.")
    t = await turns.respond(custom, history, call)
    assert t.say == "It is. I know your voice."
    assert "Do not ask who it is" in calls[1]
