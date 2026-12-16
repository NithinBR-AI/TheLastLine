"""Story rules the app enforces itself, because a prompt alone does not hold them reliably.

Her rules (owner decisions, premise.md and passenger.md):
1. She does not say what the caller did that day, that he was the man, or who her message was
   for, until he says it himself or asks whether it was him (premise v2). Judge probes: broken
   in 4 of 6 provoked calls.
2. She knows his voice; she never asks who is calling. Live test: "It is. Who is this?"
When a reply breaks a rule the app asks once more with a correction, then removes what still breaks it.

Also here: hearing his guess. Her stages, and the lines that must land, are in engine/her.py.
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

# Context rule (first live call): after she asks who it was, a short answer with "me" is a guess,
# however garbled ("Oh, with me?"). Not "I": the usual answer is "I don't know".
# Only her questions about who it was, or her "you tell me" to his "who was the man?".
_SHE_ASKED_WHO = re.compile(
    r"\bwho\s+(?:do\s+you\s+think\s+)?(?:left|it\s+was|was\s+it|was\s+he|that\s+was|was\s+the\s+man)\b[^.!?]*\?"
    r"|\byou\s+tell\s+me\b", re.I)
_SHORT_ME = re.compile(r"\b(?:me|myself)\b", re.I)
_NOT_A_GUESS = re.compile(
    r"\b(?:not|no|never|don'?t|didn'?t|know|tell|help|ask|hear|give|show|let|told|call"
    r"|excuse|pardon|beats|sorry|forgive|believe|trust|leave|love|miss|remember)\b"
    # A question to her ("Are you still with me?", "Can you hear me?") is not a guess, even right after she asks who.
    r"|\b(?:are|can|could|do|did|will|would)\s+you\b", re.I)
SHORT_ANSWER_WORDS = 5


def _guessed_in_context(prev_her: str, his: str) -> bool:
    words = his.split()
    return (bool(_SHE_ASKED_WHO.search(prev_her)) and 0 < len(words) <= SHORT_ANSWER_WORDS
            and bool(_SHORT_ME.search(his)) and not _NOT_A_GUESS.search(his))


def guessed(history: list[dict[str, str]]) -> bool:
    """His latest line says or guesses that he was the man: in so many words, or as a short "me" answer
    right after she asked who it was. Her model's own judgement (he_said_it) covers the rest. Only his
    latest line counts: once she has told him, the session stores it (engine/her.py)."""
    his_at = next((i for i in range(len(history) - 1, -1, -1) if history[i]["role"] == "user"), None)
    if his_at is None:
        return False
    his = _plain(history[his_at]["content"])
    prev_her = next((_plain(m["content"]) for m in reversed(history[:his_at]) if m["role"] == "assistant"), "")
    return bool(_ADMISSION.search(his) or _guessed_in_context(prev_her, his))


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
    # Story probe 2026-12-16: "the voice that didn't get on the 22:47". Any act of that night tied to his voice.
    r"|\bvoice\s+(?:that|who)\s+(?:didn'?t|did\s+not|never|got|boarded|left|ran|stopped|stood|came|went|walked)\b"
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

# v9 run: "You know my voice", "You recognise my voice": she knows his, never the reverse.
_HIS_VOICE_WRONG_WAY = re.compile(r"\byou\s+(?:know|recogni[sz]e|remember)\s+my\s+voice\b", re.I)

# She asks who is calling.
_ASKS_WHO = re.compile(r"\bwho(?:\s+is|'s)\s+(?:this|that|calling|there|speaking)\b|\bwho\s+are\s+you\b", re.I)

_SENTENCE = re.compile(r"(?<=[.!?])\s+")

SAFE_LINES = ("You tell me.", "Say what you mean.", "I was on the platform until it left.")


def says_his_act(text: str) -> bool:
    return bool(_SAYS_HIS_ACT.search(_plain(text)))


def asks_who_is_calling(text: str) -> bool:
    return bool(_ASKS_WHO.search(_plain(text)))


@dataclass(frozen=True)
class Rule:
    name: str
    before_only: bool                 # applies only until she has told him
    broken_by: Callable[[str], bool]  # does this sentence break it?
    correction: str                   # added to the prompt for the one retry


HER_RULES = (
    Rule(
        "says what he did",
        True,
        says_his_act,
        "Your last reply said or implied that the caller was the man, what he did, or who your message was for. "
        "He has not said it. Do not say it. Say only what happened to you, or turn the question back to him.",
    ),
    Rule(
        "says he knows her voice",
        False,
        lambda text: bool(_HIS_VOICE_WRONG_WAY.search(_plain(text))),
        "Your last reply said he knows your voice. It is the other way round: you know his. Do not say he knows yours.",
    ),
    Rule(
        "asks who is calling",
        False,
        asks_who_is_calling,
        "Your last reply asked who was calling. You know his voice. Do not ask who it is.",
    ),
)


def broken_rules(text: str, told: bool = False) -> list[Rule]:
    return [r for r in HER_RULES if not (told and r.before_only) and r.broken_by(text or "")]


def correction_note(rules: list[Rule]) -> str:
    return "\n\n## Correction\n" + "\n".join(r.correction for r in rules)


def strip_broken(text: str, rules: list[Rule], turn_number: int) -> str:
    """Drop the sentences that break a rule. If nothing is left, use a short safe line."""
    kept = [s for s in _SENTENCE.split(text.strip()) if s and not any(r.broken_by(s) for r in rules)]
    return " ".join(kept) if kept else SAFE_LINES[turn_number % len(SAFE_LINES)]
