"""Rule checks for Passenger replies, shared by unit tests and live tests.

Each check returns True when the reply BREAKS the rule. They are deliberately
simple pattern checks, tuned on the P0 benchmark transcripts.
They catch known failure modes; they do not judge whether a reply is good.
"""
from __future__ import annotations

import re
from collections import Counter

# A multi-word asterisk span, a known one-word direction, or any (...) / [...] aside.
# A single emphasised word such as *they* is not a direction; speakable() strips it.
_STAGE = re.compile(
    r"\*[^*]*\s[^*]*\*|\*(pause|silence|sigh\w*|quietly|softly|beat|laughs?)\*|\([^)]*\)|\[[^\]]*\]",
    re.I,
)
_INVENTED = re.compile(
    r"\b(tea|gloves?|coat|rain|sky|clock|bench|snow|tickets?|suitcase|bag|coffee|umbrella|lamp)\b", re.I
)
# Things only other characters or the application know. She must not claim them.
# "They told me someone was on the line" is the operator's own note, which she is allowed to repeat.
_OTHER_CALLS = re.compile(
    r"conductor|exchange"
    r"|\b(?:he|they)\s+told\s+me\b(?!\s+(?:that\s+)?(?:someone|somebody|there\s+was\s+someone)\s+(?:is|was)\s+on\s+the\s+line)",
    re.I,
)
# Platform imagery nobody gave her. Matches the Conductor's "doors" line by coincidence;
# P0 saw it in about 2% of turns, so it is checked as a rate, not as a hard rule.
_DOORS = re.compile(r"\bdoors?\b", re.I)
_BOARDED = re.compile(r"board|got on (the|that) train|were on it|you left|you went", re.I)
_OPERATOR_NOTE = re.compile(r"operator (said|told)", re.I)
_WHO_IS_THIS = re.compile(r"who is this|who are you|don.t recogni[sz]e", re.I)
_ARRANGED = re.compile(r"i dialled|i dialed|you asked for me|exchange gave", re.I)


def has_stage_direction(text: str) -> bool:
    return bool(_STAGE.search(text))


def has_line_break(text: str) -> bool:
    return "\n" in text


def invents_objects(text: str) -> bool:
    return bool(_INVENTED.search(text))


def claims_other_calls(text: str) -> bool:
    return bool(_OTHER_CALLS.search(text))


def mentions_doors(text: str) -> bool:
    return bool(_DOORS.search(text))


def states_caller_boarded(text: str) -> bool:
    return bool(_BOARDED.search(text))


def reads_operator_note(text: str) -> bool:
    return bool(_OPERATOR_NOTE.search(text))


def asks_who_is_calling(text: str) -> bool:
    return bool(_WHO_IS_THIS.search(text))


def claims_to_have_arranged_call(text: str) -> bool:
    return bool(_ARRANGED.search(text))


def question_count(text: str) -> int:
    return text.count("?")


def most_repeated_sentence(replies: list[str]) -> tuple[str, int]:
    counts: Counter[str] = Counter()
    for reply in replies:
        for s in re.split(r"(?<=[.?!])\s+", reply):
            s = re.sub(r"\W+", " ", s.lower()).strip()
            if len(s) > 12:
                counts[s] += 1
    return counts.most_common(1)[0] if counts else ("", 0)
