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
REVERSAL_NOTE = (
    "\n\n## He has said it\n"
    "He has now said or guessed that he was the man. A guess counts: if he asked, the answer is yes. "
    "What happened, from your side: he came through the station entrance late. He stopped, and did not "
    "walk down the platform to you. You saw his face. You raised your hand, and it was for him: go. "
    "Then he ran on, the last aboard, and you saw his face at the window as the train pulled out. "
    "In this reply, if you have not yet told him, say yes if he asked, and give him what he did not know, "
    "in plain words that stand on their own: you saw him stop, you raised your hand, and it was for him. "
    "You let him go. Never answer with a bare yes. Do not absolve him. After that you may speak of his face "
    "at the window, and you may own your message: it was meant for him. It was his face at the window that you "
    "saw; never say he saw yours. If he asks why you let him go, give no reason; say only what you saw: he had "
    "stopped walking. If he asks to see you, or what happens now, do not shrug it off: answer from your own side, "
    "from where you chose to be. If he apologises now, do not ask what for; he has said it. Do not accept it at once."
)
# One stage note per turn (owner decision after v5 and v6). Each note stands alone; none cancels another.
# Twice, two notes on the same turn contradicted each other: the before-guess rule against the reversal
# (v5, early-guess reversal 1.5 of 4) and against the last hint (v6, 0 of 2).
_NEVER_ATTACH = (
    "Never attach anything from that night to him: no sentence about what he did, where he stood, when he "
    "came or what he saw, even when his question mentions it."
)
BEFORE_NOTE = "\n\n## Before he says it\n" + _NEVER_ATTACH
ASK_NOTE = (
    "\n\n## Before he says it: ask him now\n" + _NEVER_ATTACH + " In this reply, "
    "ask him once, in your own words, who he thinks left you there."
)
LAST_HINT_NOTE = (
    "\n\n## Before he says it: one last hint\n"
    "You have asked him who he thinks left you there, and he still does not know. In this reply, say once "
    "and never again that the man you waited for had his voice. Say nothing else about that night or what "
    "that man did."
)
STAGE_NOTES = (BEFORE_NOTE, ASK_NOTE, LAST_HINT_NOTE, REVERSAL_NOTE)
# The ladder, by the caller's turns without a guess (owner: stage it in code; v4 run, 1 of 4 reached the hint).
ASK_AT_TURN = 3
HINT_TURNS_AFTER_ASK = 2


def her_stage_note(history: list[dict[str, str]]) -> str:
    """Exactly one of STAGE_NOTES for her next reply: before the guess, ask, last hint, or after the guess."""
    if caller_has_admitted(history):
        return REVERSAL_NOTE
    asked_at = max((i for i, m in enumerate(history)
                    if m["role"] == "assistant" and _ASKS_WHO_HE_THINKS.search(_plain(m["content"]))), default=None)
    if asked_at is None:
        return ASK_NOTE if sum(m["role"] == "user" for m in history) >= ASK_AT_TURN else BEFORE_NOTE
    since = sum(m["role"] == "user" for m in history[asked_at + 1:])
    # Exactly once: the turn the hint is due. Later turns go back to the plain before-guess note.
    return LAST_HINT_NOTE if since == HINT_TURNS_AFTER_ASK else BEFORE_NOTE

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
        "asks who is calling",
        lambda history: True,
        asks_who_is_calling,
        "Your last reply asked who was calling. You know his voice. Do not ask who it is.",
    ),
)


def broken_rules(text: str, history: list[dict[str, str]]) -> list[Rule]:
    return [r for r in HER_RULES if r.applies(history) and r.broken_by(text or "")]


def correction_note(rules: list[Rule]) -> str:
    return "\n\n## Correction\n" + "\n".join(r.correction for r in rules)


def strip_broken(text: str, rules: list[Rule], turn_number: int) -> str:
    """Drop the sentences that break a rule. If nothing is left, use a short safe line."""
    kept = [s for s in _SENTENCE.split(text.strip()) if s and not any(r.broken_by(s) for r in rules)]
    return " ".join(kept) if kept else SAFE_LINES[turn_number % len(SAFE_LINES)]
