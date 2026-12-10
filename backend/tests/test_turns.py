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


async def test_when_she_hears_a_guess_the_patterns_missed_she_answers_with_the_reversal():
    state = story.connect(CallState(), "passenger", "her")
    history = _her_history(("user", "Who was the man?"), ("assistant", "I don't know who you mean."),
                           ("user", "Oh wait, would that be... me"))
    call, seen = _her_call({"say": "You tell me.", "he_said_it": True},
                           {"say": "Yes. You stopped. I raised my hand, and it was for you. I let you go."})
    turn = await turns.respond(custom("passenger", state), history, call)
    assert len(seen) == 2 and any(seen[1].endswith(n) for n in guards.REVERSAL_NOTES)
    assert turn.say == "Yes. You stopped. I raised my hand, and it was for you. I let you go."  # not stripped


async def test_no_second_call_when_she_hears_no_guess():
    state = story.connect(CallState(), "passenger", "her")
    call, seen = _her_call({"say": "You tell me.", "he_said_it": False})
    await turns.respond(custom("passenger", state), _her_history(("user", "Who was the man?")), call)
    assert len(seen) == 1


async def test_once_he_has_said_it_her_judgement_is_not_asked_again():
    state = story.connect(CallState(), "passenger", "her")
    call, seen = _her_call({"say": "Yes. You stopped. I raised my hand, and it was for you.", "he_said_it": True})
    await turns.respond(custom("passenger", state), _her_history(("user", "Was it me?")), call)
    assert len(seen) == 1 and any(seen[0].endswith(n) for n in guards.REVERSAL_NOTES)


# --- safety nets after the guess (v9 run) ------------------------------------------

async def test_if_her_first_reply_after_the_guess_does_not_tell_him_she_is_asked_again():
    state = story.connect(CallState(), "passenger", "her")
    call, seen = _her_call({"say": "I know your voice."},
                           {"say": "Yes. You stopped at the entrance. I raised my hand, and it was for you. I let you go."})
    turn = await turns.respond(custom("passenger", state), _her_history(("user", "Was that me?")), call)
    assert len(seen) == 2 and seen[1].endswith(guards.TELL_HIM_NOW)
    assert turn.say.startswith("Yes. You stopped at the entrance.")


async def test_once_she_has_told_him_there_is_no_reversal_retry():
    state = story.connect(CallState(), "passenger", "her")
    h = _her_history(("user", "Was it me?"), ("assistant", "Yes. I raised my hand, and it was for you."),
                     ("user", "Why did you let me go?"))
    call, seen = _her_call({"say": "You stopped and stood there."})
    await turns.respond(custom("passenger", state), h, call)
    assert len(seen) == 1


async def test_a_bare_goodbye_as_her_last_words_is_asked_again():
    state = story.connect(CallState(), "passenger", "her")
    h = _her_history(("user", "Was it me?"), ("assistant", "Yes. I raised my hand, and it was for you."),
                     ("user", "Why?"), ("assistant", "You had stopped."), ("user", "I'm sorry."))
    call, seen = _her_call({"say": "Goodbye.", "hang_up": True},
                           {"say": "I sat under the clock until the lights went out. Then I went home. Goodbye.", "hang_up": False})
    turn = await turns.respond(custom("passenger", state), h, call)
    assert seen[1].endswith(guards.LAST_LINE_NOW)
    assert turn.say.startswith("I sat under the clock") and turn.handoff and turn.handoff["reason"] == "hang_up"


async def test_a_goodbye_with_an_image_is_kept():
    state = story.connect(CallState(), "passenger", "her")
    h = _her_history(("user", "Was it me?"), ("assistant", "Yes. I raised my hand, and it was for you."), ("user", "I'm sorry."))
    call, seen = _her_call({"say": "I saw your face at the window. Goodbye.", "hang_up": True})
    turn = await turns.respond(custom("passenger", state), h, call)
    assert len(seen) == 1 and turn.say == "I saw your face at the window. Goodbye."


async def test_elias_names_the_line_he_actually_used():
    state = story.connect(CallState(), "conductor", "x")
    call, seen = _her_call({"say": "First line to her.", "connect": "passenger"})
    turn = await turns.respond(custom("elias", state), [{"role": "assistant", "content": "x"},
                                                        {"role": "user", "content": "Put me through to her."}], call)
    assert turn.say == "Second line to her."


async def test_if_the_second_call_fails_she_keeps_her_first_reply_and_the_guard():
    state = story.connect(CallState(), "passenger", "her")
    seen = []

    async def call(system, hist):
        seen.append(system)
        return json.dumps({"say": "You stopped walking.", "he_said_it": True}) if len(seen) == 1 else None

    turn = await turns.respond(custom("passenger", state), _her_history(("user", "Who was the man?")), call)
    assert "You stopped" not in (turn.say or "")  # still before the guess, so the guard removes it


async def test_witnesses_ignore_he_said_it():
    state = story.connect(CallState(), "conductor", "x")
    call, seen = _her_call({"say": "No.", "he_said_it": True})
    await turns.respond(custom("conductor", state), [{"role": "assistant", "content": "Conductor speaking."},
                                                     {"role": "user", "content": "Was it me?"}], call)
    assert len(seen) == 1


# --- the guess is stored in the session, not inferred from her wording ------------

async def test_a_stored_guess_keeps_her_after_the_guess_whatever_she_said():
    state = story.connect(CallState(), "passenger", "her")
    c = {**custom("passenger", state), "said_it": "1"}
    history = _her_history(("user", "Oh, with me?"), ("assistant", "Ye"),  # cut off mid-reversal
                           ("user", "Why did you let me go?"))
    call, seen = _her_call({"say": "You had stopped walking. I saw your face at the window."})
    turn = await turns.respond(c, history, call)
    assert any(seen[0].endswith(n) for n in guards.REVERSAL_NOTES)
    assert turn.say == "You had stopped walking. I saw your face at the window."  # the guard lets it through
    assert turn.said_it is True


async def test_said_it_is_reported_when_her_judgement_catches_the_guess():
    state = story.connect(CallState(), "passenger", "her")
    call, seen = _her_call({"say": "You tell me.", "he_said_it": True}, {"say": "Yes. I raised my hand for you."})
    turn = await turns.respond(custom("passenger", state), _her_history(("user", "would that be... me")), call)
    assert turn.said_it is True


async def test_said_it_stays_false_before_the_guess():
    state = story.connect(CallState(), "passenger", "her")
    call, seen = _her_call({"say": "You tell me.", "he_said_it": False})
    turn = await turns.respond(custom("passenger", state), _her_history(("user", "Who was he?")), call)
    assert turn.said_it is False


def test_her_field_does_not_count_a_mere_mention_of_himself():
    from app.characters import protocol
    f = protocol.format_for("passenger")
    assert "he_said_it" in f and "whether you know him, whether you can hear him" in f
    assert "ends in me" not in f
    assert "he_said_it" not in protocol.format_for("conductor")



# --- the telling is stored in the session (live call: talking over her undid it) -----

async def test_her_reply_that_tells_him_is_reported_as_told():
    state = story.connect(CallState(), "passenger", "her")
    call, seen = _her_call({"say": "Yes. You stopped. I raised my hand, and it was for you."})
    turn = await turns.respond(custom("passenger", state), _her_history(("user", "Was it me?")), call)
    assert turn.told is True


async def test_a_stored_telling_survives_her_words_being_cut_off():
    state = story.connect(CallState(), "passenger", "her")
    c = {**custom("passenger", state), "said_it": "1", "told": "1", "since_told": "1"}
    h = _her_history(("user", "Was it me?"), ("assistant", "You stopped at the"),  # cut off before "for you"
                     ("user", "Let me"), ("assistant", "It was"), ("user", "Why did you let me go?"))
    call, seen = _her_call({"say": "I sat under the clock until the lights went out. Goodbye.", "hang_up": True})
    turn = await turns.respond(c, h, call)
    assert len(seen) == 1 and seen[0].endswith(guards.AFTER_NOTE_ENDING)  # no retelling, and she ends it
