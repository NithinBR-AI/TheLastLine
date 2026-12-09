"""Story rules the app enforces itself, because a prompt alone does not hold them reliably.

Her rules (owner decisions, premise.md and passenger.md):
1. She does not say what the caller did that day, or that he was the one who was supposed to
   meet her, until he says it himself. Judge probes: broken in 4 of 6 provoked calls.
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
_ADMISSION = re.compile(
    r"\bi\s+(?:got on|boarded|left|took the train|was on (?:the|that) train|got on (?:the|that) train)\b"
    r"|\bi\s+was\s+(?:the one\s+)?(?:who\s+was\s+)?(?:supposed|meant)\s+to\s+meet\b"
    r"|\bi\s+didn'?t\s+(?:come|meet|stay|get off)\b",
    re.I,
)

# She says what he did, or that he was meant to meet her. "You", "you're", "you were the one who"...
_YOU = r"\byou(?:'re|\s+are|\s+were)?\s+(?:the\s+one\s+)?(?:who\s+)?"
_SAYS_HIS_ACT = re.compile(
    _YOU + r"(?:got on|boarded|left|took the train|went)\b"
    r"|" + _YOU + r"(?:was\s+|were\s+)?(?:supposed|meant)\s+to\s+meet\b"
    r"|\byou(?:'re|\s+are|\s+were)\s+(?:the\s+one\s+)?(?:who\s+was\s+)?on\s+(?:it|the train|that train)\b"
    r"|\byou\s+(?:didn'?t|never)\s+(?:come|get off|meet)\b",
    re.I,
)

# She asks who is calling.
_ASKS_WHO = re.compile(r"\bwho(?:\s+is|'s)\s+(?:this|that|calling|there|speaking)\b|\bwho\s+are\s+you\b", re.I)

_SENTENCE = re.compile(r"(?<=[.!?])\s+")

SAFE_LINES = ("You tell me.", "Say what you mean.", "I was on the platform until it left.")


def caller_has_admitted(history: list[dict[str, str]]) -> bool:
    return any(m["role"] == "user" and _ADMISSION.search(_plain(m["content"])) for m in history)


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
        "Your last reply said what the caller did, or that he was supposed to meet you. He has not said it. "
        "Do not say it. Say only what happened to you, or turn the question back to him.",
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
