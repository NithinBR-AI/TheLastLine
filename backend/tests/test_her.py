"""Her stage machine (engine/her.py): code owns the stage, the fixed lines land, the model talks between."""
from __future__ import annotations

import json

import pytest

from app.characters import protocol, registry
from app.engine import guards, her, story, turns
from app.engine.story import CallState

BEFORE = her.block("before")
AFTER = her.block("after")


def custom(state: CallState | None = None, **extra: str) -> dict[str, str]:
    state = state or story.connect(CallState(), "passenger", "her")
    return {"character": "passenger", "state": state.to_param(), **extra}


def history(*his: str, hers: dict[int, str] | None = None) -> list[dict[str, str]]:
    """Her greeting, then his lines, with a plain reply of hers after each but the last."""
    h = [{"role": "assistant", "content": "Hello?"}]
    for i, line in enumerate(his):
        h.append({"role": "user", "content": line})
        if i < len(his) - 1:
            h.append({"role": "assistant", "content": (hers or {}).get(i, "I'm here.")})
    return h


async def play(c: dict[str, str], h: list[dict[str, str]], *replies: dict | None):
    seen: list[str] = []

    async def call(system, hist):
        seen.append(system)
        reply = replies[min(len(seen) - 1, len(replies) - 1)] if replies else None
        return json.dumps(reply) if reply is not None else None

    return await turns.respond(c, h, call), seen


# --- the guess: heard, then the fixed reversal ------------------------------------

async def test_a_clean_guess_gets_the_fixed_reversal_with_no_model_call():
    turn, seen = await play(custom(), history("Hello.", "Was it me?"))
    assert turn.say == her.REVERSAL and seen == []
    assert turn.carry == {"told_at": "2"} and turn.handoff is None


async def test_a_guess_on_her_first_line_also_gets_it():
    turn, seen = await play(custom(), history("Was it me?"))
    assert turn.say == her.REVERSAL and turn.carry == {"told_at": "1"}


async def test_her_judgement_catches_a_garbled_guess_and_her_reply_is_replaced():
    turn, seen = await play(custom(), history("Hello.", "would that be... me then"),
                            {"say": "You tell me.", "he_said_it": True})
    assert len(seen) == 1 and turn.say == her.REVERSAL and turn.carry == {"told_at": "2"}


async def test_without_a_guess_her_reply_stands_and_nothing_is_stored():
    turn, seen = await play(custom(), history("Who was the man?"), {"say": "You tell me.", "he_said_it": False})
    assert turn.say == "You tell me." and turn.carry is None


async def test_after_the_last_hint_the_reversal_says_he_had_to_be_told():
    turn, seen = await play(custom(), history("a", "b", "c", "d", "e", "Was it me?"))
    assert turn.say == her.REVERSAL_LED and turn.say.startswith("Yes. You had to be told.")


@pytest.mark.parametrize("line", ["Excuse me?", "Can you hear me?", "Are you still with me?", "Do you know me?"])
async def test_lines_that_only_mention_him_do_not_fire_the_reversal(line):
    turn, seen = await play(custom(), history("Who left you there?", line, hers={0: "Who do you think left me there?"}),
                            {"say": "I'm here.", "he_said_it": False})
    assert turn.say == "I'm here." and turn.carry is None


# --- before the guess: the ladder ----------------------------------------------------

async def test_before_the_guess_she_gets_the_before_block_only():
    turn, seen = await play(custom(), history("Hello."), {"say": "I hear you."})
    assert seen[0].endswith(BEFORE) and AFTER not in seen[0]


async def test_on_his_third_line_she_asks_who_left_her_there_in_fixed_words():
    # Story probe 2026-12-16: as a model instruction it came out as "Who do you think stayed there?".
    turn, seen = await play(custom(), history("a", "b", "c"))
    assert turn.say == her.ASK and seen == [] and turn.handoff is None and turn.carry is None


async def test_a_guess_on_his_third_line_still_gets_the_reversal():
    turn, seen = await play(custom(), history("a", "b", "Was it me?"))
    assert turn.say == her.REVERSAL and seen == []


async def test_his_short_me_after_her_ask_is_a_guess():
    turn, seen = await play(custom(), history("a", "b", "c", "Me?", hers={2: her.ASK}))
    assert turn.say == her.REVERSAL and seen == []


async def test_on_his_fifth_line_the_last_hint_is_fixed():
    turn, seen = await play(custom(), history("a", "b", "c", "d", "I really don't know."))
    assert turn.say == her.LAST_HINT and seen == []


@pytest.mark.parametrize("lines", [("Goodbye.",), ("Hello.", "Who was it?", "Bye."), ("a", "b", "c", "d", "Goodbye.")])
async def test_his_goodbye_before_the_guess_and_the_hint_gets_the_hint_then_she_hangs_up(lines):
    # Story run 2026-12-11: a caller who gave up got a bare "Goodbye."; the hint is the better last word.
    turn, seen = await play(custom(), history(*lines))
    assert seen == [] and turn.say == her.LAST_HINT and turn.handoff["reason"] == "hang_up"


async def test_his_goodbye_after_the_hint_goes_to_her():
    turn, seen = await play(custom(), history("a", "b", "c", "d", "e", "Goodbye."), {"say": "Goodbye.", "hang_up": True})
    assert len(seen) == 1 and turn.say == "Goodbye." and turn.handoff["reason"] == "hang_up"


async def test_before_the_guess_the_leak_guard_still_works():
    turn, seen = await play(custom(), history("Who was at the window?"),
                            {"say": "You stopped at the entrance."}, {"say": "I was at the far end."})
    assert turn.say == "I was at the far end." and "## Correction" in seen[1]


# --- after the telling: two replies of hers, then the fixed closing -----------------------

async def test_after_the_telling_she_gets_the_after_block_and_no_before_rules():
    turn, seen = await play(custom(told_at="2"), history("Hello.", "Was it me?", "Why did you let me go?"),
                            {"say": "You stopped and stood there."})
    assert seen[0].endswith(AFTER) and BEFORE not in seen[0]
    assert turn.say == "You stopped and stood there."  # no leak guard after the telling


async def test_the_fourth_line_after_the_telling_gets_the_fixed_closing_and_she_hangs_up():
    h = history("Hello.", "Was it me?", "What?", "Why?", "I'm sorry.", "Can I see you?")
    turn, seen = await play(custom(told_at="2"), h)
    assert seen == [] and turn.say == her.CLOSING and turn.handoff["reason"] == "hang_up"


async def test_the_third_line_after_the_telling_is_still_hers():
    # Live call 2026-12-16: "What?" right after the reversal used one of two replies; now she has three.
    h = history("Was it me?", "What?", "Sorry. Go on.", "I'm sorry.")
    turn, seen = await play(custom(told_at="1"), h, {"say": "I heard you."})
    assert len(seen) == 1 and turn.say == "I heard you." and turn.handoff is None


async def test_the_closing_answers_the_message_if_he_spoke_to_the_stationmaster():
    state = story.connect(story.connect(CallState(), "stationmaster", "x"), "passenger", "her")
    turn, seen = await play(custom(state, told_at="1"), history("Was it me?", "What?", "Sorry.", "Hm.", "And?"))
    assert turn.say == her.CLOSING_AFTER_MESSAGE == "I went home that night. I'm where I chose to be. Goodbye."


async def test_a_why_on_the_closing_turn_gets_her_reason_before_the_goodbye():
    # Live call 2026-12-16: "What?" and "Sorry. Go on." used up her replies; "Why did you let me go?" got only goodbye.
    state = story.connect(story.connect(CallState(), "stationmaster", "x"), "passenger", "her")
    h = history("Was it me?", "What?", "Sorry. Go on.", "Hm.", "Why did you let me go?")
    turn, seen = await play(custom(state, told_at="1"), h)
    assert seen == [] and turn.handoff
    assert turn.say == ("You stopped and stood there. I wouldn't wave over a man who had to stop and think about it. "
                        "I went home that night. I'm where I chose to be. Goodbye.")


async def test_the_reason_is_not_repeated_if_she_already_gave_it():
    h = history("Was it me?", "Why did you let me go?", "Sorry.", "Hm.", "But why?",
                hers={1: "You stood there. I wouldn't wave over a man who had to stop and think about it."})
    turn, seen = await play(custom(told_at="1"), h)
    assert turn.say == her.CLOSING


async def test_the_reason_comes_back_if_he_talked_over_it():
    # The app keeps only what he heard of an interrupted reply.
    h = history("Was it me?", "Why did you let me go?", "Sorry.", "Hm.", "But why?", hers={1: "You stood there. I"})
    turn, seen = await play(custom(told_at="1"), h)
    assert turn.say.startswith(her.REASON) and turn.say.endswith(her.CLOSING)


async def test_the_closing_without_a_why_is_the_plain_closing():
    turn, seen = await play(custom(told_at="1"), history("Was it me?", "Why?", "Sorry.", "Hm.", "Can I see you?"))
    assert turn.say == her.CLOSING


async def test_his_goodbye_after_the_telling_closes_at_once():
    turn, seen = await play(custom(told_at="1"), history("Was it me?", "Goodbye."))
    assert seen == [] and turn.say == her.CLOSING and turn.handoff


async def test_if_she_tries_to_hang_up_herself_after_the_telling_the_closing_is_used():
    turn, seen = await play(custom(told_at="1"), history("Was it me?", "Is that all?"),
                            {"say": "Goodbye.", "hang_up": True})
    assert turn.say == her.CLOSING and turn.handoff


# --- the stage comes from the session, never from her words ----------------------------------

async def test_her_words_alone_never_move_her_past_the_guess():
    h = history("Hello.", "Why?", hers={0: "I raised my hand, and it was for you. I let you go."})
    turn, seen = await play(custom(), h, {"say": "I'm here."})
    assert seen[0].endswith(BEFORE)


async def test_a_stored_telling_holds_even_if_her_reversal_was_cut_off():
    h = history("Was it me?", "What?", hers={0: "Ye"})  # he talked over her
    turn, seen = await play(custom(told_at="1"), h, {"say": "I wouldn't wave over a man who had to stop."})
    assert seen[0].endswith(AFTER) and her.REVERSAL not in turn.say


# --- the fixed lines and the prompt ----------------------------------------------------------

def test_the_fixed_lines_are_the_approved_wording_and_keep_her_rules():
    assert her.REVERSAL == "Yes. You stopped at the entrance. I raised my hand, and it was for you. I let you go."
    assert her.LAST_HINT == "The man I waited for had your voice."
    assert her.ASK == "Who do you think left me there?"
    assert her.CLOSING == "I sat under the clock until the lights went out. Then I went home. Goodbye."
    for line in her.FIXED_LINES:
        assert guards.broken_rules(line, told=True) == [] and "*" not in line and "[" not in line


def test_her_core_prompt_holds_no_stage():
    p = registry.prompt_text("passenger").lower()
    for stage in ("he has to say it", "you have told him", "wave over a man", "who he thinks left you"):
        assert stage not in p


def test_the_stage_blocks_carry_what_each_stage_needs():
    assert "he has to say it" in BEFORE.lower() and "never deny" in BEFORE.lower()
    assert "ASK START" not in (registry.PROMPT_DIR / "passenger.md").read_text(encoding="utf-8")  # a fixed line now
    after = AFTER.lower()
    assert "would not wave over a man who had to stop and think about it" in after  # her reason, kept
    assert "do not ask what for" in after and "do not end the call" in after
    assert "do not tell it again" in after


def test_her_reply_format_judges_only_a_guess_about_himself():
    f = protocol.format_for("passenger")
    assert "he_said_it" in f and "whether you know him, whether you can hear him" in f
    assert "he_said_it" not in protocol.format_for("conductor")


async def test_witnesses_are_untouched_by_her_stages():
    state = story.connect(CallState(), "conductor", "x")
    c = {"character": "conductor", "state": state.to_param()}
    turn, seen = await play(c, [{"role": "assistant", "content": "Conductor speaking."},
                                {"role": "user", "content": "Was it me?"}], {"say": "I don't know who he was."})
    assert len(seen) == 1 and turn.say == "I don't know who he was." and turn.carry is None


async def test_no_usable_reply_means_the_fallback_line():
    turn, seen = await play(custom(), history("Hello."), None)
    assert turn.say is None


def test_carry_into_adds_what_the_turn_carries():
    t = turns.Turn("x", carry={"told_at": "3"})
    assert turns.carry_into({"character": "passenger"}, t) == {"character": "passenger", "told_at": "3"}
    assert turns.carry_into({"a": "1"}, turns.Turn("y")) == {"a": "1"}
