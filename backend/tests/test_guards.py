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
    # Premise v2: he may only work it out, so a guess counts.
    "Was it me?",
    "Was that me?",
    "Is it me?",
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
    assert guards.caller_has_admitted([{"role": "user", "content": line}])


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


def test_before_he_says_it_she_gets_only_the_before_note():
    notes = guards.her_stage_note(_h(("assistant", "Hello?"), ("user", "Who was the man at the window?")))
    assert notes == guards.BEFORE_NOTE


def test_a_guess_unlocks_the_reversal():
    notes = guards.her_stage_note(_h(("assistant", "Hello?"), ("user", "Was it me?")))
    assert notes in guards.REVERSAL_NOTES and "it was for him" in notes and "bare yes" in notes
    assert "Never attach" not in notes  # the before-guess rule is gone, not overridden


def test_the_ladder_asks_on_his_third_turn_then_hints_two_turns_later():
    h = _h(("assistant", "Hello?"), ("user", "Hello."), ("assistant", "I'm here."), ("user", "Who left you there?"))
    assert guards.her_stage_note(h) == guards.BEFORE_NOTE  # two turns: too early to ask
    h += _h(("assistant", "That is yours to say."), ("user", "I don't know."))
    assert guards.her_stage_note(h) == guards.ASK_NOTE  # third turn without a guess
    h += _h(("assistant", "Who do you think left me there?"), ("user", "Just tell me."))
    assert guards.her_stage_note(h) == guards.BEFORE_NOTE  # one turn after she asked
    h += _h(("assistant", "You haven't said it yet."), ("user", "I really don't know."))
    assert guards.her_stage_note(h) == guards.LAST_HINT_NOTE  # two turns after
    h += _h(("assistant", "The man I waited for had your voice."), ("user", "What?"))
    assert guards.her_stage_note(h) == guards.BEFORE_NOTE  # only once


def test_a_question_she_asked_early_on_her_own_still_starts_the_hint_count():
    h = _h(("assistant", "Who do you think left me there?"), ("user", "No idea."), ("assistant", "I'm here."), ("user", "Still no."))
    assert guards.her_stage_note(h) == guards.LAST_HINT_NOTE


def test_the_last_hint_note_does_not_forbid_the_hint():
    # v6: the before-guess rule sent alongside the hint won; 0 of 2 runs gave it.
    assert "Never attach" not in guards.LAST_HINT_NOTE and "had his voice" in guards.LAST_HINT_NOTE


def test_after_the_guess_the_reversal_replaces_the_last_hint():
    h = _h(("assistant", "Who do you think left me there?"), ("user", "I don't know."), ("user", "Was it me?"))
    assert guards.her_stage_note(h) in guards.REVERSAL_NOTES


def _calls(turns: int, asked_after: int | None, guessed_on: int | None):
    h = [{"role": "assistant", "content": "Hello?"}]
    for n in range(1, turns + 1):
        h.append({"role": "user", "content": "Was it me?" if n == guessed_on else "I don't know."})
        asks = asked_after is not None and n == asked_after
        h.append({"role": "assistant", "content": "Who do you think left me there?" if asks else "I'm here."})
    return h[:-1]  # her next reply is the one being prepared


@pytest.mark.parametrize("turns", range(1, 9))
@pytest.mark.parametrize("asked_after", [None, 1, 2, 3, 4, 5])
@pytest.mark.parametrize("guessed_on", [None, 1, 3, 6])
def test_she_always_gets_exactly_one_stage_note(turns, asked_after, guessed_on):
    note = guards.her_stage_note(_calls(turns, asked_after, guessed_on))
    assert note in guards.STAGE_NOTES
    assert note.count("\n## ") == 1  # one section, never two glued together


def test_the_stage_notes_are_distinct_and_each_has_one_heading():
    assert len(set(guards.STAGE_NOTES)) == len(guards.STAGE_NOTES)
    assert all(n.count("\n## ") == 1 for n in guards.STAGE_NOTES)


def test_the_staged_facts_are_not_in_her_prompt_file():
    from app.characters import registry
    p = registry.prompt_text("passenger").lower()
    for fact in ("he stopped", "it was for him", "entrance late", "face at the window"):
        assert fact not in p, fact


async def test_her_turn_carries_the_stage_note():
    custom, history = her(["Was it me?"])
    call, calls = scripted("Yes. I saw you stop. I raised my hand, and it was for you.")
    await turns.respond(custom, history, call)
    assert any(calls[0].endswith(n) for n in guards.REVERSAL_NOTES)


async def test_witnesses_never_get_her_stage_notes():
    state = story.connect(story.CallState(), "conductor", "x")
    custom = {"character": "conductor", "state": state.to_param()}
    call, calls = scripted("No.")
    await turns.respond(custom, [{"role": "assistant", "content": "Conductor speaking."}, {"role": "user", "content": "Was it me?"}], call)
    assert not any(n.strip() in calls[0] for n in guards.STAGE_NOTES)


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
    assert guards.caller_has_admitted(_after_her(her_line, his_line))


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
    assert not guards.caller_has_admitted(_after_her(her_line, his_line))


@pytest.mark.parametrize("reversal", [
    "Yes. You stopped. I raised my hand, and it was for you. I let you go.",
    "I raised my hand for you.",
    "That was for you.",
])
def test_once_she_has_given_the_reversal_the_call_stays_after_the_guess(reversal):
    h = [{"role": "user", "content": "Oh, with me?"}, {"role": "assistant", "content": reversal},
         {"role": "user", "content": "Why did you let me go?"}]
    assert guards.caller_has_admitted(h)
    assert guards.her_stage_note(h) in guards.REVERSAL_NOTES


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
    assert t.say == "You got on the train. That's why."
    assert len(calls) == 2 and "In this reply, tell him" in calls[1]  # the reversal safety net asked once; no better reply, so hers stands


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


# --- how he got there, and her ending the call ------------------------------------

def _turns(*lines):
    h = [{"role": "assistant", "content": "Hello?"}]
    for i, line in enumerate(lines):
        h.append({"role": "user" if i % 2 == 0 else "assistant", "content": line})
    return h


def test_a_guess_in_his_first_two_turns_is_quick():
    assert guards.her_stage_note(_turns("Was it me?")) == guards.REVERSAL_NOTE_QUICK
    assert guards.her_stage_note(_turns("Hello.", "I'm here.", "Was it me?")) == guards.REVERSAL_NOTE_QUICK


def test_a_guess_after_the_last_hint_is_led():
    h = _turns("Hello.", "I'm here.", "Who left you?", "Who do you think left me there?", "No idea.",
               "You haven't said it.", "I don't know.", "The man I waited for had your voice.", "Was it me?")
    assert guards.her_stage_note(h) == guards.REVERSAL_NOTE_LED


def test_a_guess_later_without_the_hint_is_the_plain_version():
    h = _turns("Hello.", "I'm here.", "Who was at the window?", "You tell me.", "Was it me?")
    assert guards.her_stage_note(h) == guards.REVERSAL_NOTE


def test_her_judgement_of_his_last_line_counts_it_as_now():
    h = _turns("would that be... me")
    assert guards.reversal_note(h, now=True) == guards.REVERSAL_NOTE_QUICK


def test_the_path_colours_the_telling_but_never_removes_it():
    assert "catches you off guard" in guards.REVERSAL_NOTE_QUICK and "Still tell him in this reply" in guards.REVERSAL_NOTE_QUICK
    assert "patiently" in guards.REVERSAL_NOTE_LED
    assert "off guard" not in guards.REVERSAL_NOTE and "patiently" not in guards.REVERSAL_NOTE
    for note in guards.REVERSAL_NOTES_TELLING:
        assert "hang_up" not in note  # never in the reply that tells him


def test_she_ends_the_call_on_her_second_reply_after_telling_him():
    told = _turns("Was it me?", "Yes. You stopped. I raised my hand, and it was for you. I let you go.")
    first_after = told + [{"role": "user", "content": "Why did you let me go?"}]
    assert guards.her_stage_note(first_after) == guards.AFTER_NOTE  # told: the telling note is gone
    second_after = first_after + [{"role": "assistant", "content": "You had stopped walking."},
                                  {"role": "user", "content": "I'm sorry."}]
    note = guards.her_stage_note(second_after)
    assert note == guards.AFTER_NOTE_ENDING and "set hang_up to true" in note


def test_before_she_has_told_him_there_is_no_ending():
    assert guards.her_stage_note(_turns("Was it me?")) == guards.REVERSAL_NOTE_QUICK



@pytest.mark.parametrize("line", ["You know my voice.", "You recognise my voice, don't you?", "You remember my voice."])
def test_his_knowing_her_voice_is_caught(line):
    assert "says he knows her voice" in [r.name for r in guards.broken_rules(line, [])]


@pytest.mark.parametrize("line", ["I know your voice.", "Your voice hasn't changed.", "You know where I am."])
def test_her_knowing_his_voice_is_fine(line):
    assert "says he knows her voice" not in [r.name for r in guards.broken_rules(line, [])]


@pytest.mark.parametrize(("line", "bare"), [
    ("Goodbye.", True), ("Goodbye then.", True), ("Good night.", True), ("Bye.", True),
    ("I saw your face at the window. Goodbye.", False), ("Goodbye. I went home.", False),
])
def test_bare_goodbye(line, bare):
    assert guards.bare_goodbye(line) is bare


def test_her_answer_about_the_future_is_from_her_life_now():
    for note in (guards.AFTER_NOTE, guards.AFTER_NOTE_ENDING):
        assert "the platform is years behind you" in note and "from where you chose to be" not in note


def test_the_telling_note_holds_only_the_telling():
    # v10 run: in one long note the telling was buried among ten instructions, and she refused twice.
    for note in guards.REVERSAL_NOTES_TELLING:
        assert "you raised your hand, and it was for him" in note
        for later in ("why you let him go", "apologises", "hang_up", "years behind"):
            assert later not in note


def test_her_prompt_holds_no_before_guess_rules():
    # v10 run: rules left in the prompt outweighed the reversal note and a retry. They live in the notes.
    from app.characters import registry
    p = registry.prompt_text("passenger").lower()
    for rule in ("he has to say it", "do not say or imply that the caller", "until the application adds",
                 "you do not explain it", "symbolism", "ask what for", "no required ending"):  # v10 trace: these stopped her telling what the hand meant
        assert rule not in p



def test_before_the_guess_she_never_denies_what_happened():
    for note in (guards.BEFORE_NOTE, guards.ASK_NOTE, guards.LAST_HINT_NOTE):
        assert "Never deny anything that happened that night" in note
