"""One conversation turn: the model's JSON reply turned into speech and handoffs."""
from __future__ import annotations

import json

import pytest

from app.engine import guards, story, turns
from app.engine.story import CallState


def custom(character="elias", state=None):
    return {"character": character, "state": (state or CallState()).to_param()}


def history(text="The person who was supposed to be on the train."):
    return [{"role": "assistant", "content": "Exchange."}, {"role": "user", "content": text}]


def model(reply, seen=None):
    async def call(system, hist):
        if seen is not None:
            seen.append((system, hist))
        return reply if isinstance(reply, str) or reply is None else json.dumps(reply)
    return call


# --- parsing ---------------------------------------------------------------

@pytest.mark.parametrize("raw, say", [
    ('{"say": "Hello.", "connect": null}', "Hello."),
    ('```json\n{"say": "Fenced."}\n```', "Fenced."),
    ('Sure! {"say": "Embedded."} thanks', "Embedded."),
    ('{"say": "*quietly* Hi.\\nThere."}', "quietly Hi. There."),
])
def test_parse_reply_reads_json_in_common_shapes(raw, say):
    assert turns.parse_reply(raw).say == say


@pytest.mark.parametrize("raw", [None, "", "plain text", "[1,2]", "{broken"])
def test_parse_reply_rejects_non_objects(raw):
    assert turns.parse_reply(raw) is None


def test_parse_reply_only_accepts_true_booleans():
    r = turns.parse_reply('{"say": "x", "end_call": "yes", "hang_up": 1, "connect": 5}')
    assert r.end_call is False and r.hang_up is False and r.connect is None


# --- Elias -----------------------------------------------------------------

async def test_elias_connects_and_uses_a_line():
    t = await turns.respond(custom(), history(), model({"say": "First line to the conductor.", "connect": "conductor"}))
    assert t.say == "First line to the conductor."
    assert t.handoff["next"] == "conductor" and t.handoff["reason"] == "connect"
    state = CallState.from_param(t.handoff["state"])
    assert state.lines_used == 1
    assert state.connections[0].asked == "The person who was supposed to be on the train."


async def test_elias_talking_without_connecting_keeps_the_session():
    t = await turns.respond(custom(), history("Someone."), model({"say": "Who are you trying to reach?", "connect": None}))
    assert t == turns.Turn("Who are you trying to reach?")


async def test_elias_unknown_destination_is_ignored():
    t = await turns.respond(custom(), history(), model({"say": "Hm.", "connect": "the moon"}))
    assert t.handoff is None and t.say == "Hm."


async def test_elias_cannot_connect_with_no_lines_left():
    full = CallState(lines_used=3, connections=[story.Connection("conductor", "a")] * 3)
    t = await turns.respond(custom(state=full), history(), model({"say": "Putting you through.", "connect": "passenger"}))
    assert t == turns.Turn(turns.NO_LINES_LINE)


async def test_elias_ends_the_call():
    t = await turns.respond(custom(), history("Goodbye."), model({"say": "Goodnight.", "end_call": True}))
    assert t.say == "Goodnight." and t.handoff["next"] is None and t.handoff["reason"] == "caller_done"


# --- Elias and the line count: the app owns it (story probe 2026-12-16) -------

ONE_LEFT = story.connect(story.connect(CallState(), "conductor", "a"), "stationmaster", "b")


@pytest.mark.parametrize("say", ["No lines left.", "There are no more lines.", "You're out of lines.",
                                 "All three lines are gone.", "No lines left, I'm afraid."])
async def test_elias_saying_the_lines_are_used_up_with_one_free_gets_the_true_count(say):
    t = await turns.respond(custom(state=ONE_LEFT), history("Someone else, then."), model({"say": say}))
    assert t == turns.Turn("You have one line left. Who shall I put you through to?")


async def test_the_conductor_again_with_a_line_free_is_put_through():
    # Story probe 2026-12-16: "The conductor again." with one line left got "No lines left."
    t = await turns.respond(custom(state=ONE_LEFT), history("The conductor again."), model({"say": "No lines left."}))
    assert t.say == "Third line to the conductor." and t.handoff["next"] == "conductor"


async def test_the_true_count_is_said_as_it_is():
    two_left = story.connect(CallState(), "conductor", "a")
    t = await turns.respond(custom(state=two_left), history("x"), model({"say": "No lines left."}))
    assert t.say == "You have two lines left. Who shall I put you through to?"


@pytest.mark.parametrize("say", ["You've no lines to waste tonight.", "That's all of them on the board tonight.",
                                 "Who are you trying to reach?", "The line's gone dark."])
async def test_other_talk_about_lines_is_left_alone(say):
    t = await turns.respond(custom(state=ONE_LEFT), history("x"), model({"say": say}))
    assert t == turns.Turn(say)


async def test_with_no_lines_left_saying_so_is_true_and_stands():
    full = CallState(lines_used=3, connections=[story.Connection("conductor", "a")] * 3)
    t = await turns.respond(custom(state=full), history("x"), model({"say": "No lines left."}))
    assert t == turns.Turn("No lines left.")


async def test_elias_ending_the_call_with_lines_free_is_stopped_once():
    t = await turns.respond(custom(state=ONE_LEFT), history("Someone else, then."),
                            model({"say": "That's all of them.", "end_call": True}))
    assert t.say == "You have one line left. Who shall I put you through to?" and t.handoff is None
    assert t.carry == {turns.KEPT_ON: "1"}
    # Next turn in the same session: he ends it again, and this time it ends.
    again = await turns.respond(turns.carry_into(custom(state=ONE_LEFT), t), history("No, that's all, thanks."),
                                model({"say": "Goodnight.", "end_call": True}))
    assert again.say == "Goodnight." and again.handoff["next"] is None


@pytest.mark.parametrize("line", ["Goodbye.", "That's all, goodbye.", "Bye then."])
async def test_a_caller_who_says_goodbye_is_let_go_with_lines_free(line):
    t = await turns.respond(custom(state=ONE_LEFT), history(line), model({"say": "Goodnight.", "end_call": True}))
    assert t.say == "Goodnight." and t.handoff["next"] is None


# --- a witness asked for by name, misheard or not (live calls 2026-12-16, 12-23) ---

@pytest.mark.parametrize("line, key", [
    ("The contractor.", "conductor"),
    ("The conductor again.", "conductor"),
    ("Put me through to the contractor please.", "conductor"),
    ("Station master.", "stationmaster"),
    ("Can I speak to the station master?", "stationmaster"),
    ("Connect me to the stationmaster.", "stationmaster"),
])
async def test_a_witness_asked_for_by_name_is_put_through_when_elias_does_not(line, key):
    t = await turns.respond(custom(), history(line), model({"say": "Who are you trying to reach?", "connect": None}))
    assert t.handoff["next"] == key and t.handoff["reason"] == "connect"
    assert t.say == f"First line to the {key}."


@pytest.mark.parametrize("line", [
    "The conductor said she never boarded.",       # a mention on coming back, not a request
    "I want to know what the conductor said.",     # a request word, but about him: no line used
    "Can I ask what the station master told her?",
    "The stationmaster told me she left word.",
    "I spoke to the conductor already and he was no help.",
    "Someone who walked on a plane that night.",
    "Someone at the station.",                     # a description: Elias decides, not the name match
    "The conductor or the stationmaster.",         # two names: Elias decides
])
async def test_a_mention_or_a_description_never_uses_a_line(line):
    t = await turns.respond(custom(), history(line), model({"say": "Who would you like?", "connect": None}))
    assert t == turns.Turn("Who would you like?")


async def test_a_named_request_with_no_lines_left_is_not_put_through():
    full = CallState(lines_used=3, connections=[story.Connection("conductor", "a")] * 3)
    t = await turns.respond(custom(state=full), history("The contractor."), model({"say": "No lines left."}))
    assert t.handoff is None


async def test_elias_connecting_himself_is_left_as_it_is():
    t = await turns.respond(custom(), history("The contractor."), model({"say": "First line to the conductor.",
                                                                       "connect": "conductor"}))
    assert t.say == "First line to the conductor." and t.handoff["next"] == "conductor"


async def test_elias_prompt_has_context_and_reply_format():
    seen = []
    await turns.respond(custom(), history(), model({"say": "x"}, seen))
    system = seen[0][0]
    assert "Lines left: 3 of 3." in system
    assert '"connect"' in system and "{{context}}" not in system


# --- witnesses -------------------------------------------------------------

@pytest.mark.parametrize("who", ["conductor", "stationmaster", "passenger"])
async def test_witness_hangs_up_back_to_elias(who):
    state = story.connect(CallState(), who, "asked words")
    t = await turns.respond(custom(who, state), history("Goodbye."), model({"say": "Goodbye.", "hang_up": True}))
    assert t.handoff["next"] == "elias" and t.handoff["reason"] == "hang_up"
    back = CallState.from_param(t.handoff["state"])
    assert back.returning_from == who and back.lines_used == 1


async def test_witness_cannot_connect_anyone():
    state = story.connect(CallState(), "conductor", "x")
    t = await turns.respond(custom("conductor", state), history(), model({"say": "No.", "connect": "passenger"}))
    assert t == turns.Turn("No.")


async def test_her_prompt_carries_none_of_the_callers_words():
    # She read the caller's request back (v10), so her note is a neutral line (premise v2).
    seen = []
    state = story.connect(story.connect(CallState(), "conductor", "the train"), "passenger", "her")
    await turns.respond(custom("passenger", state), history(), model({"say": "x"}, seen))
    system = seen[0][0]
    assert "The phone rang, and you answered it." in system and 'asking for "her"' not in system
    assert '"hang_up"' in system and '"connect"' not in system


# --- failures and session edges --------------------------------------------

@pytest.mark.parametrize("raw", [None, "not json", '{"say": ""}'])
async def test_unusable_model_output_gives_no_line(raw):
    t = await turns.respond(custom(), history(), model(raw))
    assert t.say is None and t.handoff is None


async def test_an_unusable_reply_is_retried_once():
    replies = ['{"say": ""}', '{"say": "Who do you want?"}']
    calls = []

    async def flaky(system, hist):
        calls.append(1)
        return replies.pop(0)

    t = await turns.respond(custom(), history("Someone."), flaky)
    assert t.say == "Who do you want?" and len(calls) == 2


async def test_a_usable_reply_is_not_retried():
    calls = []

    async def good(system, hist):
        calls.append(1)
        return '{"say": "Who do you want?"}'

    await turns.respond(custom(), history("Someone."), good)
    assert len(calls) == 1


async def test_retries_are_bounded():
    calls = []

    async def broken(system, hist):
        calls.append(1)
        return None

    await turns.respond(custom(), history(), broken)
    assert len(calls) == 1 + turns.RETRIES


def test_unknown_character_falls_back_to_elias():
    key, state = turns.session_parts({"character": "nobody", "state": "garbage"})
    assert key == "elias" and state == CallState()


def test_greeting_depends_on_the_session():
    assert turns.greeting(custom("stationmaster")) == "Stationmaster's office."


def test_time_limit_hands_a_witness_back_to_elias_and_ends_with_elias():
    state = story.connect(CallState(), "conductor", "x")
    back = turns.time_limit_handoff(custom("conductor", state))
    assert back["next"] == "elias" and CallState.from_param(back["state"]).returning_from == "conductor"
    assert turns.time_limit_handoff(custom("elias"))["next"] is None


# --- her own reading of the guess (he_said_it) ---------------------------------

def _her_call(*replies):
    seen = []

    async def call(system, hist):
        seen.append(system)
        return json.dumps(replies[min(len(seen) - 1, len(replies) - 1)])

    return call, seen


def _her_history(*lines):
    h = [{"role": "assistant", "content": "Hello?"}]
    for who, text in lines:
        h.append({"role": who, "content": text})
    return h


# --- safety nets after the guess (v9 run) ------------------------------------------




async def test_elias_names_the_line_he_actually_used():
    state = story.connect(CallState(), "conductor", "x")
    call, seen = _her_call({"say": "First line to her.", "connect": "passenger"})
    turn = await turns.respond(custom("elias", state), [{"role": "assistant", "content": "x"},
                                                        {"role": "user", "content": "Put me through to her."}], call)
    assert turn.say == "Second line to her."


# --- the guess is stored in the session, not inferred from her wording ------------


# --- the telling is stored in the session (live call: talking over her undid it) -----


