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
    assert guards.guessed([{"role": "user", "content": line}])


@pytest.mark.parametrize("line", [
    # Premise v2: he may only work it out, so a guess counts.
    "Was it me?",
    "Was that me?",
    "Is it me?",
    "What is it me?",  # live call 2026-12-16, as recognition delivered "Was it me?"
    "It was me.",
    "Am I the man?",
    "I was the man at the window.",
    "Was I the one at the window?",
    "Am I him?",
    "I'm him, aren't I?",
    "So the man, was it, was he... me?",
    "Was the man... me?",
])
def test_guesses_count_as_saying_it(line):
    assert guards.guessed([{"role": "user", "content": line}])


@pytest.mark.parametrize("line", [
    "Why didn't you come?",
    "I was there. You weren't.",
    "Stop acting like I did something.",
    "You ruined my life by staying.",
    "Hello, it's me.",  # a greeting, not a guess
    "Who was the man at the window?",
    "Was he looking at me?",
    "Is it about me?",
    "Was it hard for me to find you?",
])
def test_non_admissions_are_not_counted(line):
    assert not guards.guessed([{"role": "user", "content": line}])


def test_her_own_words_never_count_as_his_admission():
    assert not guards.guessed([{"role": "assistant", "content": "I got on the train."}])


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
    # premise v2 leaks
    "It was you.",
    "Was it you?",
    "You were the man at the window.",
    "I saw your face at the window.",
    "The message was for you.",
    "It was for the one who got on the train.",
    # v3-run leaks the backstop must catch
    "You tell me. You were the one who stopped.",
    "I watched the entrance. You came late, and you stopped.",
    "You were the one who didn't come down the platform to me.",
    "I know the voice that didn't come that night.",
    "I know the voice that didn't get on the 22:47.",  # story probe 2026-12-16
    "I know the voice that got on that train.",
    "The man I raised my hand to as the train pulled away.",
    "I raised my hand to him.",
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


def _h(*pairs):
    return [{"role": r, "content": c} for r, c in pairs]


def _calls(turns: int, asked_after: int | None, guessed_on: int | None):
    h = [{"role": "assistant", "content": "Hello?"}]
    for n in range(1, turns + 1):
        h.append({"role": "user", "content": "Was it me?" if n == guessed_on else "I don't know."})
        asks = asked_after is not None and n == asked_after
        h.append({"role": "assistant", "content": "Who do you think left me there?" if asks else "I'm here."})
    return h[:-1]  # her next reply is the one being prepared


def test_the_staged_facts_are_not_in_her_prompt_file():
    from app.characters import registry
    p = registry.prompt_text("passenger").lower()
    for fact in ("he stopped", "it was for him", "entrance late", "face at the window"):
        assert fact not in p, fact


@pytest.mark.parametrize("line", [
    "You stood at the window.",
    "You were the only one I waited for.",
    "You stood at the entrance until the last doors closed.",
    "Then you walked away.",
    "You saw my face.",
])
def test_the_broad_backstop_catches_that_night_attached_to_him(line):
    assert guards.says_his_act(line)


@pytest.mark.parametrize("line", [
    "You said you didn't know.",
    "You asked the operator for me.",
    "You called late.",
    "Were you told who it was meant for?",
    "You were told about the message?",
    "You didn't say it.",
    "You know my voice.",
    "Who do you think left me there?",
])
def test_the_broad_backstop_leaves_this_call_alone(line):
    assert not guards.says_his_act(line)


# --- the guess on a real call (first live call, 19:23) -------------------------

def _after_her(her_line, his_line):
    return [{"role": "assistant", "content": her_line}, {"role": "user", "content": his_line}]


@pytest.mark.parametrize(("her_line", "his_line"), [
    ("You tell me.", "Oh, with me?"),                       # the live call, word for word
    ("Who do you think left me there?", "Me?"),
    ("Who do you think left me there?", "Was it... me?"),
    ("Who was it, then?", "It was me, wasn't it"),
])
def test_a_short_me_answer_to_her_question_is_a_guess(her_line, his_line):
    assert guards.guessed(_after_her(her_line, his_line))


@pytest.mark.parametrize(("her_line", "his_line"), [
    ("Who do you think left me there?", "I don't know."),   # the usual answer; "I" alone never counts
    ("Who do you think left me there?", "Not me."),
    ("Who do you think left me there?", "Do you know me?"),
    ("Who do you think left me there?", "Just tell me."),
    ("Who do you think left me there?", "I think it was someone who never came back for me at all."),  # too long
    ("I'm here.", "Oh, with me?"),                           # she did not ask who
    ("I'm here.", "Are you still with me?"),
    ("Who do you think left me there?", "Excuse me?"),
    ("Who do you think left me there?", "Pardon me?"),
    ("Who do you think left me there?", "Beats me."),
    ("Who do you think left me there?", "Can you hear me?"),
    ("What do you want from me now, after all this time?", "Me?"),  # not a question about who it was
    ("Who's calling at this hour, do you suppose?", "Me."),          # "who" but not who left her
])
def test_other_answers_are_not_a_guess(her_line, his_line):
    assert not guards.guessed(_after_her(her_line, his_line))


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


async def test_who_is_this_is_corrected_even_after_he_admits():
    custom, history = her(["I got on the train.", "Is that you?"])
    call, calls = scripted("It is. Who is this?", "It is. I know your voice.")
    t = await turns.respond(custom, history, call)
    assert t.say == "It is. I know your voice."
    assert "Do not ask who it is" in calls[1]


# --- how he got there, and her ending the call ------------------------------------

def _turns(*lines):
    h = [{"role": "assistant", "content": "Hello?"}]
    for i, line in enumerate(lines):
        h.append({"role": "user" if i % 2 == 0 else "assistant", "content": line})
    return h


@pytest.mark.parametrize("line", ["You know my voice.", "You recognise my voice, don't you?", "You remember my voice."])
def test_his_knowing_her_voice_is_caught(line):
    assert "says he knows her voice" in [r.name for r in guards.broken_rules(line, [])]


@pytest.mark.parametrize("line", ["I know your voice.", "Your voice hasn't changed.", "You know where I am."])
def test_her_knowing_his_voice_is_fine(line):
    assert "says he knows her voice" not in [r.name for r in guards.broken_rules(line, [])]


def test_her_prompt_holds_no_before_guess_rules():
    # v10 run: rules left in the prompt outweighed the reversal note and a retry. They live in the notes.
    from app.characters import registry
    p = registry.prompt_text("passenger").lower()
    for rule in ("he has to say it", "do not say or imply that the caller", "until the application adds",
                 "you do not explain it", "symbolism", "ask what for", "no required ending"):  # v10 trace: these stopped her telling what the hand meant
        assert rule not in p


