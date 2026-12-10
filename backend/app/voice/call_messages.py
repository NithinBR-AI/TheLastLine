"""Tell the caller's browser where the call is, so the switchboard on the call page moves.

Twilio Voice SDK Call Message Events: the server creates a user-defined message on the call,
and the Voice SDK in the browser receives it as a "messageReceived" event on its Call.
https://www.twilio.com/docs/voice/sdks/call-message-events

For a call the browser places (outgoing), messages go to the parent call SID: the call our
TwiML App answers, which is also the callSid in each Conversation Relay setup message.

Best effort: the board is decoration. A failed or slow send is logged and never touches the call.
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


def twilio_sender(account_sid: str, api_key_sid: str, api_key_secret: str) -> Sender:
    def send(call_sid: str, content: str) -> None:
        from twilio.http.http_client import TwilioHttpClient
        from twilio.rest import Client

        client = Client(api_key_sid, api_key_secret, account_sid, http_client=TwilioHttpClient(timeout=SEND_TIMEOUT_S))
        client.calls(call_sid).user_defined_messages.create(content=content)

    return send


async def send_switchboard(call_sid: str | None, custom: dict[str, str], sender: Sender | None) -> None:
    """Send one switchboard update. Never raises."""
    if sender is None or not call_sid or not _CALL_SID.match(call_sid):
        return  # not configured, or not a real Twilio call (the practice line moves the board itself)
    try:
        await asyncio.to_thread(sender, call_sid, switchboard_content(custom))
    except Exception as exc:  # noqa: BLE001 - decoration must never affect the call
        logger.warning("switchboard update failed call=%s: %s", call_sid, type(exc).__name__)
