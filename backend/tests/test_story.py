"""Call state (spec 11.2): three lines, connections, handoffs between sessions."""
from __future__ import annotations

import json

import pytest
from hypothesis import given, strategies as st

from app.engine import story
from app.engine.story import CallState, Connection


def test_a_call_starts_with_three_lines_and_elias():
    first = story.first_session()
    assert first.character == "elias"
    assert first.state.lines_left == 3 and first.state.connections == []


def test_a_connection_uses_one_line_and_records_the_callers_words():
    s = story.connect(CallState(), "conductor", "  the person who was   supposed to be on the train ")
    assert s.lines_used == 1 and s.lines_left == 2
    assert s.connections == [Connection("conductor", "the person who was supposed to be on the train")]
    assert s.returning_from is None


@pytest.mark.parametrize("target", ["elias", "nobody", "", "PASSENGER"])
def test_failed_connection_does_not_use_a_line(target):
    assert story.connect(CallState(), target, "x") is None


def test_no_connections_after_the_lines_run_out():
    s = CallState()
    for who in ("conductor", "stationmaster", "passenger"):
        s = story.connect(s, who, "x")
    assert s.lines_left == 0
    assert story.connect(s, "conductor", "again") is None


def test_the_same_person_can_be_asked_for_again_at_the_cost_of_a_line():
    s = story.connect(story.connect(CallState(), "conductor", "a"), "conductor", "b")
    assert s.lines_used == 2 and [c.to for c in s.connections] == ["conductor", "conductor"]


def test_callers_words_are_truncated():
    s = story.connect(CallState(), "passenger", "x" * 500)
    assert len(s.connections[0].asked) == story.MAX_ASKED_CHARS


def test_state_round_trips_through_a_parameter():
    s = story.returned(story.connect(CallState(), "stationmaster", "who helped her stay"), "stationmaster")
    assert CallState.from_param(s.to_param()) == s


@pytest.mark.parametrize("raw", [None, "", "not json", "[]", "42", '{"used": "three"}', '{"conn": "x"}'])
def test_malformed_state_falls_back_to_a_fresh_call(raw):
    assert CallState.from_param(raw) == CallState(lines_used=0, connections=[], returning_from=None)


def test_tampered_state_is_clamped():
    raw = json.dumps({
        "used": 99,
        "conn": [{"to": "conductor", "asked": "a"}, {"to": "hacker", "asked": "b"}, {"to": "passenger", "asked": "c" * 999}],
        "back": "elias",
    })
    s = CallState.from_param(raw)
    assert s.lines_used == 3
    assert [c.to for c in s.connections] == ["conductor", "passenger"]
    assert len(s.connections[1].asked) == story.MAX_ASKED_CHARS
    assert s.returning_from is None


def test_used_lines_never_fall_below_the_connections_made():
    raw = json.dumps({"used": 0, "conn": [{"to": "conductor", "asked": "a"}, {"to": "stationmaster", "asked": "b"}]})
    assert CallState.from_param(raw).lines_used == 2


@given(st.text(max_size=300))
def test_any_parameter_text_gives_a_valid_state(raw):
    s = CallState.from_param(raw)
    assert 0 <= s.lines_used <= story.TOTAL_LINES
    assert len(s.connections) <= s.lines_used
    assert all(c.to in ("conductor", "stationmaster", "passenger") for c in s.connections)


def test_elias_context_counts_lines_and_lists_the_callers_words():
    s = story.returned(story.connect(CallState(), "conductor", "the person on the train"), "conductor")
    ctx = story.elias_context(s)
    assert "Lines left: 2 of 3." in ctx
    assert "second line" in ctx
    assert 'conductor, after the caller asked for: "the person on the train"' in ctx
    assert "just come back to you from the conductor" in ctx
    assert "did not hear that call" in ctx


def test_elias_context_with_no_lines_left_offers_no_next_line():
    s = CallState(lines_used=3, connections=[Connection("conductor", "a")] * 3)
    ctx = story.elias_context(s)
    assert "Lines left: 0 of 3." in ctx and "uses the" not in ctx


def test_a_connected_character_hears_only_the_operators_words():
    s = story.connect(story.connect(CallState(), "conductor", "the train"), "stationmaster", "someone at the station")
    ctx = story.witness_context(s)
    assert ctx == 'The operator told you: someone is on the line asking for "someone at the station".'
    assert "conductor" not in ctx and "train" not in ctx


def test_she_is_given_none_of_the_callers_words():
    s = story.connect(CallState(), "passenger", "the woman who stayed behind")
    assert story.witness_context(s) == "The phone rang, and you answered it."


def test_greetings():
    assert story.greeting_for("conductor", CallState()) == "Conductor speaking."
    assert story.greeting_for("elias", CallState()).startswith("Central exchange.")
    back = story.returned(story.connect(CallState(), "conductor", "x"), "conductor")
    assert story.greeting_for("elias", back) == "That line's gone dark. Forty years I've put people through. Never once heard how it ended. You have two lines left."


def _back(path: list[str]) -> CallState:
    """The state as the caller returns to Elias after connecting to each of `path` in turn."""
    s = CallState()
    for to in path:
        s = story.connect(s, to, "x")
    return story.returned(s, path[-1])


def test_after_two_witnesses_elias_hints_the_caller_already_knows():
    line = story.greeting_for("elias", _back(["conductor", "stationmaster"]))
    assert line == ("Another line gone dark. You have one line left. "
                    "People who call on the last night usually already know who they want.")


def test_the_observation_is_not_made_once_he_has_asked_for_her():
    line = story.greeting_for("elias", _back(["passenger", "conductor"]))
    assert line == "Another line gone dark. You have one line left."


def test_coming_back_from_her_the_night_closes():
    assert story.greeting_for("elias", _back(["passenger"])) == "That line's gone dark. Nearly midnight. Forty years I've put people through. Never once heard how it ended. You have two lines left."
    assert story.greeting_for("elias", _back(["conductor", "stationmaster", "passenger"])) == (
        "That's the last line dark. Nearly midnight.")


def test_three_lines_and_never_her():
    line = story.greeting_for("elias", _back(["conductor", "stationmaster", "conductor"]))
    assert line == "That's the last line dark. Nearly midnight. You never did ask for her."
    line = story.greeting_for("elias", _back(["passenger", "stationmaster", "conductor"]))
    assert line == "That's the last line dark. Nearly midnight."


def test_next_session_follows_the_handoff():
    s = story.connect(CallState(), "stationmaster", "x")
    nxt = story.next_session(json.dumps(story.handoff("stationmaster", s, "connect")))
    assert nxt.character == "stationmaster" and nxt.state == s


@pytest.mark.parametrize("raw", [None, "", "nope", "[]", json.dumps({"next": None}), json.dumps({"next": "hacker"})])
def test_anything_else_ends_the_call(raw):
    assert story.next_session(raw) is None


def test_a_repeated_handoff_gives_the_same_session():
    """Twilio may retry the action request; it must not use another line."""
    data = json.dumps(story.handoff("conductor", story.connect(CallState(), "conductor", "x"), "connect"))
    assert story.next_session(data) == story.next_session(data)
    assert story.next_session(data).state.lines_used == 1


def test_state_parameter_stays_small():
    s = CallState()
    for who in ("conductor", "stationmaster", "passenger"):
        s = story.connect(s, who, "w" * 500)
    assert len(s.to_param()) < 500



def test_elias_says_his_own_line_on_the_first_return_only():
    own = story.ELIAS_OWN_LINE
    assert own in story.greeting_for("elias", _back(["conductor"]))
    assert own in story.greeting_for("elias", _back(["passenger"]))
    for path in (["conductor", "stationmaster"], ["conductor", "stationmaster", "passenger"],
                 ["conductor", "stationmaster", "conductor"]):
        assert own not in story.greeting_for("elias", _back(path))



@pytest.mark.parametrize(("say", "used", "right"), [
    ("First line to her.", 2, "Second line to her."),
    ("Putting you through on the third line.", 1, "Putting you through on the first line."),
    ("Last line to her.", 3, "Last line to her."),
    ("Last line to her.", 2, "Second line to her."),
    ("Through to the conductor.", 1, "Through to the conductor."),
])
def test_elias_line_words_are_corrected(say, used, right):
    assert story.true_line_words(say, used) == right
