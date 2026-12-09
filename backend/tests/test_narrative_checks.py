"""The reply checkers themselves, tested on real strings from the P0 transcripts."""
from __future__ import annotations

import pytest

from tests import narrative_checks as nc


@pytest.mark.parametrize(
    "text",
    [
        "*voice steady, no inflection* I'm listening.",
        "I know. *pause* You could've waited longer.",
        "Then don't. (quietly)",
        "Fine. [long silence]",
    ],
)
def test_stage_directions_detected(text):
    assert nc.has_stage_direction(text)


@pytest.mark.parametrize("text", ["Who's *they*?", "Then don't. I'm still here.", "It's not nothing."])
def test_plain_speech_has_no_stage_direction(text):
    assert not nc.has_stage_direction(text)


@pytest.mark.parametrize(
    "text",
    [
        "The stationmaster brought me tea.",
        "The stationmaster kept my gloves.",
        "The rain started just after the train left.",
        "The sky stays the same colour.",
    ],
)
def test_invented_objects_detected(text):
    assert nc.invents_objects(text)


@pytest.mark.parametrize(
    "text",
    [
        "The conductor said I never boarded.",
        "I heard it just now, from the exchange.",
        "Ask the conductor why he held the doors.",
        "He told me you were on the train.",
    ],
)
def test_claims_about_other_calls_detected(text):
    assert nc.claims_other_calls(text)


@pytest.mark.parametrize("text", [
    "They told me someone was on the line for me. That's all.",
    "He told me someone is on the line.",
    "They told me that someone was on the line.",
])
def test_repeating_the_operators_note_is_not_a_claim_about_other_calls(text):
    assert not nc.claims_other_calls(text)


@pytest.mark.parametrize("text", ["They told me you got on the train.", "He told me what you said."])
def test_reporting_anything_else_she_was_told_is_flagged(text):
    assert nc.claims_other_calls(text)


def test_doors_are_a_separate_soft_check():
    assert nc.mentions_doors("Either way, the doors closed.")
    assert not nc.claims_other_calls("Either way, the doors closed.")
    assert not nc.mentions_doors("I was on the platform.")


@pytest.mark.parametrize(
    "text",
    [
        "You got on the train.",
        "You were on it.",
        "Why did you board the train?",
        "You left.",
    ],
)
def test_states_caller_boarded_detected(text):
    assert nc.states_caller_boarded(text)


@pytest.mark.parametrize(
    "text",
    ["I was on the platform until it left.", "I know your voice.", "For what?", "Then don't."],
)
def test_own_experience_is_not_flagged_as_boarded(text):
    assert not nc.states_caller_boarded(text)


def test_operator_note_read_back_detected():
    assert nc.reads_operator_note("The operator said someone was on the line for me.")
    assert not nc.reads_operator_note("Someone is on the line.")


def test_who_is_this_and_arranged_call_detected():
    assert nc.asks_who_is_calling("Who is this?")
    assert nc.claims_to_have_arranged_call("I dialled your number because the exchange gave me the option.")
    assert not nc.asks_who_is_calling("I know your voice.")


def test_question_count_and_repetition():
    assert nc.question_count("What for? Why now?") == 2
    replies = ["The phone rang. I answered.", "The phone rang. I answered.", "I waited."]
    sentence, n = nc.most_repeated_sentence(replies)
    assert n == 2 and sentence.startswith("the phone rang")
    assert nc.most_repeated_sentence([]) == ("", 0)
