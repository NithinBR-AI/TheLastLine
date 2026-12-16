"""Her part of the call: a stage machine the app owns, and the lines that must land (2026-12-11).

Why it exists. One model call per turn used to play her, keep track of the plot, obey about sixty rules
and judge the caller's guess. Every failure from the v8 story runs to the live calls was the plot-tracking
part: a rule from the wrong stage winning ("You haven't said it yet" after the guess, "What for?" after the
reversal), the stage read back from her own words and broken when he talked over her, the reversal and the
ending left to the model and then policed with retries. Elias's fixed lines never failed once.

So code owns the stage, the beats that must land are fixed lines, and her model only talks between the
beats, given only that stage's instructions (passenger.md: core prompt plus one stage block).

Stages, by his turns with her (n = his lines so far, this one included):
- before:  the model, with the before block
- ask:     n == ASK_AT_TURN, no guess yet: the fixed question who he thinks left her there, no model call
- hint:    n == HINT_AT_TURN, no guess yet: the fixed last hint, no model call
- told:    his guess is heard (the patterns, or her model's he_said_it): the fixed reversal, no model call,
           stored by the session as told_at
- after:   the model, with the after block, for CLOSE_AFTER - 1 replies (three)
- closing: CLOSE_AFTER lines after the telling, or his goodbye: the fixed closing, and she hangs up;
           her reason first if he asks why and has not yet heard it
The stage is never read back from her words, so an interruption cannot change it.
"""
from __future__ import annotations

import re

from app.characters import registry
from app.engine import story

ASK_AT_TURN = 3      # she asks who he thinks left her there
HINT_AT_TURN = 5     # the fixed last hint, if he has still not guessed
# His lines after the telling: three model replies, then the closing. Was 3 (two replies): on the live call
# of 2026-12-16 "What?" straight after the reversal, the most natural thing to say, used one of them.
CLOSE_AFTER = 4
TOLD_AT = "told_at"  # the session keeps his turn number when she told him

# Owner-approved wording, 2026-12-11.
REVERSAL = "Yes. You stopped at the entrance. I raised my hand, and it was for you. I let you go."
REVERSAL_LED = ("Yes. You had to be told. You stopped at the entrance. I raised my hand, and it was for you. "
                "I let you go.")
LAST_HINT = "The man I waited for had your voice."
# Owner-approved 2026-12-16: as a model instruction it came out as "Who do you think stayed there?".
ASK = "Who do you think left me there?"
CLOSING = "I sat under the clock until the lights went out. Then I went home. Goodbye."
# If he spoke to the Stationmaster, her closing answers the message he was given.
CLOSING_AFTER_MESSAGE = "I went home that night. I'm where I chose to be. Goodbye."
# If his line on the closing turn asks why, her reason comes first (live call 2026-12-16: "What?" and
# "Sorry. Go on." used up her two replies, and "Why did you let me go?" got only the goodbye).
REASON = "You stopped and stood there. I wouldn't wave over a man who had to stop and think about it."
FIXED_LINES = (ASK, REVERSAL, REVERSAL_LED, LAST_HINT, CLOSING, CLOSING_AFTER_MESSAGE, REASON)

_GOODBYE = re.compile(r"\b(?:good\s*-?\s*bye|bye|good\s*night|farewell)\b", re.I)
_WHY = re.compile(r"\bwhy\b", re.I)


def _his_line(history: list[dict[str, str]]) -> str:
    return next((m["content"] for m in reversed(history) if m["role"] == "user"), "")


def reason_due(history: list[dict[str, str]]) -> bool:
    """He asks why, and she has not yet given her reason in words he heard (an interruption keeps only those)."""
    said = " ".join(m["content"] for m in history if m["role"] == "assistant").lower()
    return bool(_WHY.search(_his_line(history))) and "wave over" not in said


def his_turns(history: list[dict[str, str]]) -> int:
    return sum(m["role"] == "user" for m in history)


def says_goodbye(history: list[dict[str, str]]) -> bool:
    return bool(_GOODBYE.search(_his_line(history)))


def told_at(custom: dict[str, str]) -> int | None:
    value = custom.get(TOLD_AT, "")
    return int(value) if value.isdigit() else None


def reversal(turn: int) -> str:
    """Led if he only got there after the last hint."""
    return REVERSAL_LED if turn > HINT_AT_TURN else REVERSAL


def closing_for(state: story.CallState) -> str:
    return CLOSING_AFTER_MESSAGE if any(c.to == "stationmaster" for c in state.connections) else CLOSING


def block(name: str) -> str:
    """One stage block from passenger.md, ready to append to her prompt."""
    return "\n\n" + registry.prompt_block("passenger", name.upper())
