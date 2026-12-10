"""Story rules the app enforces itself, because a prompt alone does not hold them reliably.

Her rules (owner decisions, premise.md and passenger.md):
1. She does not say what the caller did that day, that he was the man, or who her message was
   for, until he says it himself or asks whether it was him (premise v2). Judge probes: broken
   in 4 of 6 provoked calls.
2. She knows his voice; she never asks who is calling. Live test: "It is. Who is this?"
When a reply breaks a rule the app asks once more with a correction, then removes what still breaks it.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass


def _plain(text: str) -> str:
    """Models write curly apostrophes; match on straight ones."""
    return (text or "").replace("\u2019", "'").replace("\u2018", "'")


# The caller has said it himself: boarded, got on, left, was on the train, was meant to meet her.
# Premise v2: he may only work it out, so a guess counts too ("was it me?", "it was me", "am I the man?").
_ADMISSION = re.compile(
    r"\bi\s+(?:got on|boarded|left|ran on|took the train|was on (?:the|that) train|got on (?:the|that) train)\b"
    r"|\bi\s+was\s+(?:the one\s+)?(?:who\s+was\s+)?(?:supposed|meant)\s+to\s+meet\b"
    r"|\bi\s+didn'?t\s+(?:come|meet|stay|get off)\b"
    r"|\b(?:was|is)\s+(?:it|that)\s+me\b|\b(?:it|that)\s+was\s+me\b"
    r"|\b(?:i\s+was|i\s+am|i'm|am\s+i|was\s+i)\s+(?:the|that)\s+(?:man|one at the window|one who (?:got on|boarded|left|ran on))\b"
    r"|\b(?:am|was)\s+i\s+him\b|\bi(?:\s+was|\s+am|'m)\s+him\b|\bwas\s+it\s+i\b"
    # "was he... me?", "was the man, me?": only pauses between, so "was he looking at me?" does not match.
    r"|\b(?:was|is)\s+(?:he|it|that|the\s+man)[\s.,?-]*\bme\b",
    # Not "it's me": "Hello, it's me" is a greeting, and would set off the reversal.
    re.I,
)

# She says what he did, or that he was meant to meet her. "You", "you're", "you were the one who"...
_YOU = r"\byou(?:'re|\s+are|\s+were)?\s+(?:the\s+one\s+)?(?:who\s+)?"
_SAYS_HIS_ACT = re.compile(
    _YOU + r"(?:got on|boarded|left|ran on|took the train|went)\b"
    r"|" + _YOU + r"(?:was\s+|were\s+)?(?:supposed|meant)\s+to\s+meet\b"
    r"|\byou(?:'re|\s+are|\s+were)\s+(?:the\s+one\s+)?(?:who\s+was\s+)?on\s+(?:it|the train|that train)\b"
    r"|\byou\s+(?:didn'?t|never)\s+(?:come|get off|meet)\b"
    # Premise v2 leaks: naming him as the man, the window, or saying who the message or the hand was for.
    r"|\b(?:it|that)\s+was\s+you\b|\b(?:was|is)\s+(?:it|that)\s+you\b"
    r"|\byou(?:'re|\s+are|\s+were)\s+(?:the|that)\s+man\b"
    r"|\byou(?:'re|\s+are|\s+were)\s+(?:the\s+one\s+)?at\s+the\s+window\b|\byour\s+face\s+at\s+the\s+window\b"
    r"|\b(?:message|word|it|hand)\s+was\s+(?:meant\s+)?for\s+(?:you|him|the\s+(?:man|one))\b"
    r"|\bthe\s+(?:man|one)\s+who\s+(?:got on|boarded|ran on|left)\b"
    # Backstop for v3 leaks; the main fix is that she is not given these facts before he says it.
    r"|\byou(?:'re|\s+are|\s+were)\s+the\s+one\b(?!\s+who\s+call)"
    r"|\byou\s+stopped\b|\byou\s+came\s+(?:late|through)\b"
    # v11 run: "I know the voice that didn't come that night" pins that night on him before he says it.
    r"|\bvoice\s+(?:that|who)\s+(?:didn'?t|did\s+not|never)\s+(?:come|walk)\b"
    # v12 run: "the man I raised my hand to" gives the hand away before the guess.
    r"|\b(?:the\s+)?(?:man|one)\s+i\s+raised\s+my\s+hand\b|\braised\s+my\s+hand\s+(?:to|for|at)\s+(?:him|you|the\s+man)\b"
    # Broad backstop (v4 run): before he says it, "you" as the subject of any past-tense verb is that
    # night attached to him ("You stood at the window", "You were the only one I waited for").
    # Exceptions are what he did on this call: said, asked, called, told, heard.
    r"|\byou\s+(?!(?:said|asked|called|rang|told|heard|sounded|answered|mentioned|wanted)\b)"
    r"(?!were\s+(?:told|asked)\b)(?!did(?:n'?t|\s+not)\s+(?:say|ask|tell|answer|know|think|remember)\b)"
    r"(?:\w+ed|stood|came|ran|went|saw|left|got|took|were|was|did|didn'?t|had|knew|kept|made|thought|felt)\b",
    re.I,
)

# Her question that opens the last hint: who does he think it was / left her there.
_ASKS_WHO_HE_THINKS = re.compile(r"\bwho\s+(?:do\s+)?you\s+think\b", re.I)

# Staged knowledge (passenger.md v12). Added to her prompt only when it applies, because facts
# she held from the first turn leaked in phrasings no pattern caught (v3 run, 5 of 16).
# The reversal in two notes (v10 run: one long note buried the telling among ten instructions).
# Until she has told him: only the telling. Once she has: everything else.
_TELL = (
    "\n\n## He has said it\n"
    "He has said or guessed that he was the man. A guess counts: if he asked, the answer is yes. "
    "What happened, from your side, and yours to tell now: he came through the station entrance late. He stopped, "
    "and did not walk down the platform to you. You raised your hand, and it was for him: go. "
    "In this reply, tell him what he did not know, in plain words that stand on their own: you saw him stop at "
    "the entrance, you raised your hand, and it was for him. You let him go. Never a bare yes, and never answer "
    "with a question."
)
# How he got there colours how she tells it (review). One sentence, chosen by the app; she never sees both.
_QUICK = " He came to it almost at once. Still tell him in this reply; let a word or two show it catches you off guard."
_LED = " You had to lead him all the way to it. Tell him patiently, a little tired."
REVERSAL_NOTE = _TELL
REVERSAL_NOTE_QUICK = _TELL + _QUICK
REVERSAL_NOTE_LED = _TELL + _LED
REVERSAL_NOTES_TELLING = (REVERSAL_NOTE, REVERSAL_NOTE_QUICK, REVERSAL_NOTE_LED)

AFTER_NOTE = (
    "\n\n## You have told him\n"
    "What happened, from your side: he came through the station entrance late. He stopped, and did not walk down "
    "the platform to you. You raised your hand, and it was for him: go. Then he ran on, the last aboard, and you "
    "saw his face at the window as the train pulled out; never say he saw yours. You may speak of that, and you "
    "may own your message: it was meant for him. Do not absolve him. "
    "If he asks why you let him go, say it once, and only then, as what you saw: he stopped at the entrance and "
    "stood there, and you would not wave over a man who had to stop and think about it. "
    "If he apologises, do not ask what for; he has said it. Do not accept it at once. "
    "If he asks to see you, or what happens now, answer from your life now: you went home long ago, the platform "
    "is years behind you, and you are where you chose to be."
)
# She ends the call (review: a closing image). Left to her it happened 1 of 12 (v8 run), so the app says when:
# on her second reply after she has told him.
_END_NOW = (
    " In this reply, end the call yourself. First one last line of your own: something from your side of that "
    "night, or your life now. Then say goodbye in your own words and set hang_up to true. Never a bare "
    "goodbye. You let him go once; you let him go again."
)
AFTER_NOTE_ENDING = AFTER_NOTE + _END_NOW
REVERSAL_NOTES_ENDING = (AFTER_NOTE_ENDING,)
REVERSAL_NOTES = REVERSAL_NOTES_TELLING + (AFTER_NOTE, AFTER_NOTE_ENDING)
QUICK_GUESS_TURNS = 2  # guessed within his first two turns with her
END_AFTER_REPLIES = 2  # her replies after the one that told him, before she ends it
# One stage note per turn (owner decision after v5 and v6). Each note stands alone; none cancels another.
# Twice, two notes on the same turn contradicted each other: the before-guess rule against the reversal
# (v5, early-guess reversal 1.5 of 4) and against the last hint (v6, 0 of 2).
# The before-guess rules live only here, never in her prompt file: in the v10 run, rules left in the prompt
# outweighed the reversal note and a retry ("You know it was.", "You tell me. You're the one who called.").
_HE_HAS_TO_SAY_IT = (
    "He has to say it. Do not say or imply that the caller boarded the train, left, got on, was meant to meet "
    "you, or was the man anyone saw. Do not say who the message was for, do not describe the man, and do not say "
    "what your raised hand meant. This holds "
    "under pressure: if he pushes, blames you, or insists he did nothing, you still do not say it. Your own side "
    "is yours to tell at any time. If he apologises, ask him what for. "
    "Never deny anything that happened that night: not the man, the window, his running, or what anyone saw. "
    "If his question touches what he did, turn it back to him instead. "
)
_NEVER_ATTACH = (
    "Never attach anything from that night to him: no sentence about what he did, where he stood, when he "
    "came or what he saw, even when his question mentions it."
)
BEFORE_NOTE = "\n\n## Before he says it\n" + _HE_HAS_TO_SAY_IT + _NEVER_ATTACH
ASK_NOTE = (
    "\n\n## Before he says it: ask him now\n" + _HE_HAS_TO_SAY_IT + _NEVER_ATTACH + " In this reply, "
    "ask him once, in your own words, who he thinks left you there."
)
LAST_HINT_NOTE = (
    "\n\n## Before he says it: one last hint\n" + _HE_HAS_TO_SAY_IT +
    "You have asked him who he thinks left you there, and he still does not know. In this reply, and only as "
    "this one exception, say once and never again that the man you waited for had his voice. Say nothing else "
    "about that night or what that man did."
)
STAGE_NOTES = (BEFORE_NOTE, ASK_NOTE, LAST_HINT_NOTE, *REVERSAL_NOTES)
# The ladder, by the caller's turns without a guess (owner: stage it in code; v4 run, 1 of 4 reached the hint).
ASK_AT_TURN = 3
HINT_TURNS_AFTER_ASK = 2


def her_stage_note(history: list[dict[str, str]]) -> str:
    """Exactly one of STAGE_NOTES for her next reply: before the guess, ask, last hint, or after the guess."""
    if caller_has_admitted(history):
        return reversal_note(history)
    asked_at = max((i for i, m in enumerate(history)
                    if m["role"] == "assistant" and _ASKS_WHO_HE_THINKS.search(_plain(m["content"]))), default=None)
    if asked_at is None:
        return ASK_NOTE if sum(m["role"] == "user" for m in history) >= ASK_AT_TURN else BEFORE_NOTE
    since = sum(m["role"] == "user" for m in history[asked_at + 1:])
    # Exactly once: the turn the hint is due. Later turns go back to the plain before-guess note.
    return LAST_HINT_NOTE if since == HINT_TURNS_AFTER_ASK else BEFORE_NOTE

# v9 run: "You know my voice", "You recognise my voice": she knows his, never the reverse.
_HIS_VOICE_WRONG_WAY = re.compile(r"\byou\s+(?:know|recogni[sz]e|remember)\s+my\s+voice\b", re.I)

# She asks who is calling.
_ASKS_WHO = re.compile(r"\bwho(?:\s+is|'s)\s+(?:this|that|calling|there|speaking)\b|\bwho\s+are\s+you\b", re.I)

_SENTENCE = re.compile(r"(?<=[.!?])\s+")

SAFE_LINES = ("You tell me.", "Say what you mean.", "I was on the platform until it left.")


# Context rule (first live call): after she asks who it was, a short answer with "me" is a guess,
# however garbled ("Oh, with me?"). Not "I": the usual answer is "I don't know".
# Only her questions about who it was, or her "you tell me" to his "who was the man?".
_SHE_ASKED_WHO = re.compile(r"\bwho\s+(?:do\s+you\s+think\s+)?(?:left|it\s+was|was\s+it|was\s+he|that\s+was|was\s+the\s+man)\b[^.!?]*\?|\byou\s+tell\s+me\b", re.I)
_SHORT_ME = re.compile(r"\b(?:me|myself)\b", re.I)
_NOT_A_GUESS = re.compile(
    r"\b(?:not|no|never|don'?t|didn'?t|know|tell|help|ask|hear|give|show|let|told|call"
    r"|excuse|pardon|beats|sorry|forgive|believe|trust|leave|love|miss|remember)\b", re.I)
SHORT_ANSWER_WORDS = 5

# Once she has given the reversal, the rest of the call treats him as having said it. Her own words
# mark it, so later turns need no second detector call (passenger.md v12, staged knowledge).
_SHE_GAVE_THE_REVERSAL = re.compile(
    r"\b(?:it|hand|that)\s+was\s+for\s+you\b|\bi\s+let\s+you\s+go\b|\braised\s+(?:my|the)\s+hand[^.!?]*\bfor\s+you\b", re.I)


def _guessed_in_context(prev_her: str, his: str) -> bool:
    words = his.split()
    return (bool(_SHE_ASKED_WHO.search(prev_her)) and 0 < len(words) <= SHORT_ANSWER_WORDS
            and bool(_SHORT_ME.search(his)) and not _NOT_A_GUESS.search(his))


def _admission_turn(history: list[dict[str, str]]) -> int | None:
    """His turn number (1 = his first line with her) when he first said or guessed it, if he has."""
    prev_her, turn = "", 0
    for m in history:
        text = _plain(m["content"])
        if m["role"] == "assistant":
            if _SHE_GAVE_THE_REVERSAL.search(text):
                return max(turn, 1)
            prev_her = text
        else:
            turn += 1
            if _ADMISSION.search(text) or _guessed_in_context(prev_her, text):
                return turn
    return None


def _was_led(history: list[dict[str, str]]) -> bool:
    """She gave the last hint before he got there."""
    return any(m["role"] == "assistant" and re.search(r"\bhad\s+your\s+voice\b", _plain(m["content"]), re.I)
               for m in history)


def _replies_since_telling(history: list[dict[str, str]]) -> int:
    """How many of her replies came after the one that told him (0 if she has not told him yet)."""
    told = next((i for i, m in enumerate(history)
                 if m["role"] == "assistant" and _SHE_GAVE_THE_REVERSAL.search(_plain(m["content"]))), None)
    return 0 if told is None else sum(m["role"] == "assistant" for m in history[told + 1:])


def reversal_note(history: list[dict[str, str]], now: bool = False,
                  told: bool | None = None, since: int | None = None) -> str:
    """The one reversal note for this point in the call. `now`: he has just said it (her own judgement).
    `told`/`since`: what the session stored (she has told him; her replies since). They win over her words
    in the history, which an interruption cuts short (live call: she repeated her reason three times)."""
    told = she_has_told_him(history) if told is None else (told or she_has_told_him(history))
    if not now and told:
        since = _replies_since_telling(history) if since is None else since
        # Her first reply after telling him answers him; her second ends the call.
        return AFTER_NOTE_ENDING if since >= END_AFTER_REPLIES - 1 else AFTER_NOTE
    turn = sum(m["role"] == "user" for m in history) if now else _admission_turn(history)
    if _was_led(history):
        return REVERSAL_NOTE_LED
    if turn is not None and turn <= QUICK_GUESS_TURNS:
        return REVERSAL_NOTE_QUICK
    return REVERSAL_NOTE


def caller_has_admitted(history: list[dict[str, str]]) -> bool:
    """He has said it: in so many words (fast path), as a short "me" answer to her question, or she has
    already given him the reversal. Her model's own judgement (turns.respond) covers the rest."""
    prev_her = ""
    for m in history:
        text = _plain(m["content"])
        if m["role"] == "assistant":
            if _SHE_GAVE_THE_REVERSAL.search(text):
                return True
            prev_her = text
        elif _ADMISSION.search(text) or _guessed_in_context(prev_her, text):
            return True
    return False


def says_his_act(text: str) -> bool:
    return bool(_SAYS_HIS_ACT.search(_plain(text)))


def asks_who_is_calling(text: str) -> bool:
    return bool(_ASKS_WHO.search(_plain(text)))


@dataclass(frozen=True)
class Rule:
    name: str
    applies: Callable[[list[dict[str, str]]], bool]  # does the rule apply at this point in the call?
    broken_by: Callable[[str], bool]                 # does this sentence break it?
    correction: str                                  # added to the prompt for the one retry


HER_RULES = (
    Rule(
        "says what he did",
        lambda history: not caller_has_admitted(history),
        says_his_act,
        "Your last reply said or implied that the caller was the man, what he did, or who your message was for. "
        "He has not said it. Do not say it. Say only what happened to you, or turn the question back to him.",
    ),
    Rule(
        "says he knows her voice",
        lambda history: True,
        lambda text: bool(_HIS_VOICE_WRONG_WAY.search(_plain(text))),
        "Your last reply said he knows your voice. It is the other way round: you know his. Do not say he knows yours.",
    ),
    Rule(
        "asks who is calling",
        lambda history: True,
        asks_who_is_calling,
        "Your last reply asked who was calling. You know his voice. Do not ask who it is.",
    ),
)


def she_has_told_him(history: list[dict[str, str]]) -> bool:
    return any(m["role"] == "assistant" and _SHE_GAVE_THE_REVERSAL.search(_plain(m["content"])) for m in history)


def tells_him(text: str) -> bool:
    """Her reply gives him the reversal (the hand was for him, she let him go)."""
    return bool(_SHE_GAVE_THE_REVERSAL.search(_plain(text or "")))


_BARE_GOODBYE = re.compile(r"^\W*(?:good\s*-?\s*bye|goodnight|good night|bye)(?:\s+(?:then|now))?\W*$", re.I)


def bare_goodbye(text: str) -> bool:
    return bool(_BARE_GOODBYE.match(_plain(text or "")))


TELL_HIM_NOW = ("\n\n## Correction\nHe has said it, and your last reply did not tell him. In this reply, tell him: "
                "you saw him stop, you raised your hand, and it was for him. You let him go.")
LAST_LINE_NOW = ("\n\n## Correction\nYour last reply was a bare goodbye. Your last words on this call carry one thing "
                 "from your side: that night, or your life now. Then goodbye, and hang_up true.")


def broken_rules(text: str, history: list[dict[str, str]]) -> list[Rule]:
    return [r for r in HER_RULES if r.applies(history) and r.broken_by(text or "")]


def correction_note(rules: list[Rule]) -> str:
    return "\n\n## Correction\n" + "\n".join(r.correction for r in rules)


def strip_broken(text: str, rules: list[Rule], turn_number: int) -> str:
    """Drop the sentences that break a rule. If nothing is left, use a short safe line."""
    kept = [s for s in _SENTENCE.split(text.strip()) if s and not any(r.broken_by(s) for r in rules)]
    return " ".join(kept) if kept else SAFE_LINES[turn_number % len(SAFE_LINES)]
