"""The reply checkers themselves, tested on real strings from earlier model runs."""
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


def test_line_breaks_detected():
    assert nc.has_line_break("I waited.\nThen I went home.")
    assert not nc.has_line_break("I waited. Then I went home.")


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
