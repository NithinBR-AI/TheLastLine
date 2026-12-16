"""Rule checks for replies, used by the live tests.

Each check returns True when the reply BREAKS the rule. They are deliberately simple
pattern checks for known failure modes; they do not judge whether a reply is good.
The story's own rules (what she may say, and when) are in app/engine/guards.py.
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
_WHO_IS_THIS = re.compile(r"who is this|who are you|don.t recogni[sz]e", re.I)
_ARRANGED = re.compile(r"i dialled|i dialed|you asked for me|exchange gave", re.I)


def has_stage_direction(text: str) -> bool:
    return bool(_STAGE.search(text))


def has_line_break(text: str) -> bool:
    return "\n" in text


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
