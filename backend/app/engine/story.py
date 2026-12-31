"""Call state: three lines, who the caller has been connected to, and which session comes next.

The state travels with the call, so no database is needed and any server instance can
handle any session (spike S0: Vercel does not keep a caller on one instance):
- passed into each Conversation Relay session as a TwiML <Parameter> ("state"),
- passed back out in the session's `end` message (handoffData),
- read by /twiml/after, which starts the next session.
Everything read back in is validated and clamped, never trusted as-is.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app.characters.registry import CHARACTERS, OPERATOR, RETURN_SOUND, SOUNDS, WITNESSES

TOTAL_LINES = 3
MAX_ASKED_CHARS = 120


@dataclass
class Connection:
    to: str
    asked: str  # the caller's own words when asking for this person


@dataclass
class CallState:
    lines_used: int = 0
    connections: list[Connection] = field(default_factory=list)
    returning_from: str | None = None

    @property
    def lines_left(self) -> int:
        return TOTAL_LINES - self.lines_used

    def to_param(self) -> str:
        return json.dumps(
            {
                "used": self.lines_used,
                "conn": [{"to": c.to, "asked": c.asked} for c in self.connections],
                "back": self.returning_from,
            },
            separators=(",", ":"),
        )

    @classmethod
    def from_param(cls, raw: str | None) -> "CallState":
        """Parse state from a parameter. Anything malformed falls back to safe values."""
        try:
            data = json.loads(raw) if raw else {}
        except (TypeError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        connections = []
        for item in data.get("conn") or []:
            if isinstance(item, dict) and item.get("to") in WITNESSES:
                connections.append(Connection(item["to"], str(item.get("asked") or "")[:MAX_ASKED_CHARS]))
        connections = connections[:TOTAL_LINES]
        used = data.get("used")
        used = used if isinstance(used, int) else len(connections)
        used = max(len(connections), min(TOTAL_LINES, used))
        back = data.get("back") if data.get("back") in WITNESSES else None
        return cls(lines_used=used, connections=connections, returning_from=back)


def connect(state: CallState, to: str, asked: str) -> CallState | None:
    """Use one line to connect. None if `to` is not someone on the board or no lines are left."""
    if to not in WITNESSES or state.lines_left <= 0:
        return None
    asked = " ".join(asked.split())[:MAX_ASKED_CHARS]
    return CallState(
        lines_used=state.lines_used + 1,
        connections=[*state.connections, Connection(to, asked)],
        returning_from=None,
    )


def returned(state: CallState, from_key: str) -> CallState:
    return CallState(state.lines_used, list(state.connections), from_key if from_key in WITNESSES else None)


_ORDINAL = {1: "first", 2: "second", 3: "third"}
_COUNT = {0: "no lines", 1: "one line", 2: "two lines", 3: "three lines"}


def elias_context(state: CallState) -> str:
    lines = [f"Lines left: {state.lines_left} of {TOTAL_LINES}."]
    if state.lines_left > 0:
        lines.append(f"If you connect now, it uses the {_ORDINAL[state.lines_used + 1]} line.")
    if state.connections:
        lines.append("Connections so far, with the caller's own words when asking:")
        for i, c in enumerate(state.connections, 1):
            lines.append(f'{i}. {c.to}, after the caller asked for: "{c.asked}"')
    else:
        lines.append("No connections yet.")
    if state.returning_from:
        lines.append(f"The caller has just come back to you from the {state.returning_from}. You did not hear that call.")
    return "\n".join(lines)


def witness_context(state: CallState) -> str:
    """What a connected character is told: only what the operator said when putting the call through.

    She is never given the caller's words: with them she read the note back and described
    herself in them ("you asked for the woman who stayed behind"), despite prompt rules (passenger.md v8, v9).
    """
    last = state.connections[-1] if state.connections else None
    if last and last.to == "passenger":
        # Nothing worth reciting: in v10 she read "someone is on the line for you" back once.
        return "The phone rang, and you answered it."
    asked = last.asked if last else ""
    if asked:
        return f'The operator told you: someone is on the line asking for "{asked}".'
    return "The operator told you: someone is on the line for you."


def context_for(key: str, state: CallState) -> str:
    return elias_context(state) if key == OPERATOR else witness_context(state)


_DARK = {1: "That line's gone dark.", 2: "Another line gone dark.", 3: "That's the last line dark."}

# Elias saying the lines are used up. Only plain statements of it: "you've no lines to waste" or
# "that's all of them on the board tonight" are not (story probe 2026-12-16: "No lines left." with one free).
_NO_LINES = re.compile(
    r"\bno\s+(?:more\s+)?lines?\s+(?:left|remaining)\b|\bno\s+more\s+lines\b|\bout\s+of\s+lines\b"
    r"|\ball\s+(?:the\s+|your\s+|three\s+)*lines\s+(?:are\s+|have\s+been\s+)?(?:gone|used)\b",
    re.I,
)


# The witnesses' names as speech recognition delivers them ("contractor", "station master").
_NAMES = {
    "conductor": re.compile(r"\b(?:conductor|conducter|contractor|conductors|contractors)\b", re.I),
    "stationmaster": re.compile(r"\bstation\s*-?\s*masters?\b|\bstation\s+manager\b", re.I),
}
# A request: "put me through", "connect me", "can I speak to", "I want", "please".
_REQUEST = re.compile(
    r"\b(?:put\s+me\s+through|put\s+me\s+on|connect\s+me|get\s+me|give\s+me|i\s+want|i'?d\s+like|i\s+need"
    r"|can\s+i\s+(?:speak|talk)|let\s+me\s+(?:speak|talk)|please)\b", re.I)
# A mention, not a request: "the conductor said she never boarded".
_MENTION = re.compile(r"\b(?:said|says|told|tells|saw|knew|thinks|thought|was|were|is)\b", re.I)
SHORT_REQUEST_WORDS = 4


def asked_by_name(line: str) -> str | None:
    """The witness the caller asks for by name, misheard or not. Only a request: a short line that is just
    the name ("The conductor again."), or one with a request in it ("put me through to the station master").
    A mention ("the conductor said she never boarded") is not a request, so it never uses a line."""
    line = (line or "").replace("\u2019", "'")
    named = [key for key, rx in _NAMES.items() if rx.search(line)]
    if len(named) != 1:
        return None
    if _MENTION.search(line):  # "I want to know what the conductor said" is about him, not a request for him
        return None
    if _REQUEST.search(line) or len(line.split()) <= SHORT_REQUEST_WORDS:
        return named[0]
    return None


def connect_line(key: str, lines_used: int) -> str:
    """Said by the app when it puts a named request through that Elias did not."""
    return f"{_ORDINAL[lines_used].capitalize()} line to the {key}."


def claims_no_lines(say: str | None) -> bool:
    return bool(_NO_LINES.search((say or "").replace("\u2019", "'")))


def free_lines_line(state: CallState) -> str:
    """Said by the app when Elias wrongly says the lines are used up, or hangs up on a caller with lines left."""
    return f"You have {_COUNT[state.lines_left]} left. Who shall I put you through to?"
# Elias's one personal line, on the first return only (owner-approved wording, option a).
ELIAS_OWN_LINE = "Forty years I've put people through. Never once heard how it ended."


_LINE_WORD = re.compile(r"\b(first|second|third|last)(\s+line)\b", re.I)


def true_line_words(say: str, lines_used: int) -> str:
    """Elias names the line he actually used ("First line to her" on the second was seen in the v9 run)."""
    def fix(m: re.Match) -> str:
        word = m.group(1)
        if word.lower() == "last" and lines_used == TOTAL_LINES:
            return m.group(0)
        right = _ORDINAL.get(lines_used, word)
        return (right.capitalize() if word[0].isupper() else right) + m.group(2)
    return _LINE_WORD.sub(fix, say)


def greeting_for(key: str, state: CallState) -> str:
    """First words of a session. Elias's greeting changes when the caller comes back.

    Fixed text, not the model, so the story's turning points always land (premise v2):
    after two connections that were not to her, Elias hints the caller already knows who he
    wants; the last line closes the night.
    """
    if key != OPERATOR or not state.returning_from:
        return CHARACTERS[key].greeting
    dark = _DARK.get(state.lines_used, _DARK[1])
    left = _COUNT[state.lines_left]
    asked_for_her = any(c.to == "passenger" for c in state.connections)
    own = f" {ELIAS_OWN_LINE}" if state.lines_used == 1 else ""
    if state.returning_from == "passenger":
        return f"{dark} Nearly midnight.{own}" + (f" You have {left} left." if state.lines_left else "")
    if state.lines_left == 0:
        return f"{dark} Nearly midnight." + ("" if asked_for_her else " You never did ask for her.")
    if state.lines_used == 2 and not asked_for_her:
        return f"{dark} You have {left} left. People who call on the last night usually already know who they want."
    return f"{dark}{own} You have {left} left."


def sound_for(key: str, state: CallState) -> str | None:
    """The handoff sound file played before this session, or None (the call opens straight into Elias)."""
    if key == OPERATOR:
        return RETURN_SOUND if state.returning_from else None
    return SOUNDS.get(key)


@dataclass(frozen=True)
class NextSession:
    character: str
    state: CallState


def handoff(next_key: str | None, state: CallState, reason: str) -> dict:
    return {"next": next_key, "state": state.to_param(), "reason": reason}


def next_session(handoff_data: str | None) -> NextSession | None:
    """Read a session's handoff and decide what comes next. None means end the call."""
    try:
        data = json.loads(handoff_data) if handoff_data else None
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    key = data.get("next")
    if key not in CHARACTERS:
        return None
    return NextSession(key, CallState.from_param(data.get("state")))


def first_session() -> NextSession:
    return NextSession(OPERATOR, CallState())
