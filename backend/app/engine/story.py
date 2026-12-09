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
from dataclasses import dataclass, field

from app.characters.registry import CHARACTERS, OPERATOR, WITNESSES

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
    """What a connected character is told: only what the operator said when putting the call through."""
    asked = state.connections[-1].asked if state.connections else ""
    if asked:
        return f'The operator told you: someone is on the line asking for "{asked}".'
    return "The operator told you: someone is on the line for you."


def context_for(key: str, state: CallState) -> str:
    return elias_context(state) if key == OPERATOR else witness_context(state)


def greeting_for(key: str, state: CallState) -> str:
    """First words of a session. Elias's greeting changes when the caller comes back."""
    if key != OPERATOR or not state.returning_from:
        return CHARACTERS[key].greeting
    if state.lines_left == 0:
        return "You're back on the exchange. That was your last line."
    return f"You're back on the exchange. You have {_COUNT[state.lines_left]} left."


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
