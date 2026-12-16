"""Tell the caller's browser where the call is, so the switchboard on the call page moves.

Twilio Voice SDK Call Message Events: the server creates a user-defined message on the call,
and the Voice SDK in the browser receives it as a "messageReceived" event on its Call.
https://www.twilio.com/docs/voice/sdks/call-message-events

For a call the browser places (outgoing), messages go to the parent call SID: the call our
TwiML App answers, which is also the callSid in each Conversation Relay setup message.

Best effort: the board is decoration. A failed or slow send is logged and never touches the call.
Phone calls have no page, so nothing is sent for them (has_page).
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Callable

from app.engine import turns

logger = logging.getLogger(__name__)
# The Twilio library logs every request and its headers at INFO; that buried the call logs on Vercel.
logging.getLogger("twilio.http_client").setLevel(logging.WARNING)

SEND_TIMEOUT_S = 3.0
# A real Twilio call SID. The practice line's "CA-practice-..." ids never match, so it never calls Twilio.
_CALL_SID = re.compile(r"^CA[0-9a-f]{32}$")

# (call_sid, content) -> None; raises on failure. Injected in tests.
Sender = Callable[[str, str], None]


def switchboard_content(custom: dict[str, str]) -> str:
    """Who is on the line now and how many lines are used, from the session's parameters."""
    key, state = turns.session_parts(custom)
    return json.dumps({"type": "switchboard", "character": key, "linesUsed": state.lines_used}, separators=(",", ":"))


# The wiring panel: what Twilio is doing on the call, never what anyone said or where the story is.
# Only these fields, with these types, are ever sent; everything else is dropped.
WIRE_EVENTS = {"session", "reconnect", "reply", "interrupt", "handoff"}
_WIRE_FIELDS: dict[str, type | tuple[type, ...]] = {
    "character": str, "seconds": (int, float), "fallback": bool, "late": bool, "heard_chars": int,
    "reason": str, "next": str, "uninterruptible": bool, "voice": str, "provider": str, "language": str,
}
_WIRE_REASONS = {"connect", "hang_up", "time_limit", "caller_done"}
_WIRE_CHARACTERS = {"elias", "conductor", "stationmaster", "passenger"}


def wire_content(event: dict) -> str | None:
    """One wiring-panel message, or None if the event is not one the panel shows."""
    name = event.get("event")
    if name not in WIRE_EVENTS:
        return None
    out: dict = {"type": "wire", "event": name}
    for key, kind in _WIRE_FIELDS.items():
        value = event.get(key)
        if isinstance(value, kind) and not (kind is int and isinstance(value, bool)):
            out[key] = value
    if out.get("character") not in _WIRE_CHARACTERS:
        out.pop("character", None)
    if out.get("next") not in _WIRE_CHARACTERS:
        out.pop("next", None)
    if out.get("reason") not in _WIRE_REASONS:
        out.pop("reason", None)
    for key in ("voice", "provider", "language"):
        if key in out:
            out[key] = out[key][:40]
    return json.dumps(out, separators=(",", ":"))


def twilio_sender(account_sid: str, api_key_sid: str, api_key_secret: str) -> Sender:
    def send(call_sid: str, content: str) -> None:
        from twilio.http.http_client import TwilioHttpClient
        from twilio.rest import Client

        client = Client(api_key_sid, api_key_secret, account_sid, http_client=TwilioHttpClient(timeout=SEND_TIMEOUT_S))
        client.calls(call_sid).user_defined_messages.create(content=content)

    return send


def has_page(caller: str | None) -> bool:
    """Whether the caller has a call page to update. A browser call comes from "client:<identity>"
    (the Voice SDK); a phone call comes from a number, has no page, and would only log failed sends."""
    return isinstance(caller, str) and caller.startswith("client:")


async def _send(call_sid: str | None, content: str | None, sender: Sender | None, what: str) -> None:
    if content is None or sender is None or not call_sid or not _CALL_SID.match(call_sid):
        return  # nothing to send, not configured, or not a real Twilio call (the practice line)
    try:
        await asyncio.to_thread(sender, call_sid, content)
    except Exception as exc:  # noqa: BLE001 - decoration must never affect the call
        logger.warning("%s update failed call=%s: %s", what, call_sid, type(exc).__name__)


async def send_switchboard(call_sid: str | None, custom: dict[str, str], sender: Sender | None) -> None:
    """Send one switchboard update. Never raises."""
    await _send(call_sid, switchboard_content(custom), sender, "switchboard")


async def send_wire(call_sid: str | None, event: dict, sender: Sender | None) -> None:
    """Send one wiring-panel event. Never raises."""
    await _send(call_sid, wire_content(event), sender, "wiring")
