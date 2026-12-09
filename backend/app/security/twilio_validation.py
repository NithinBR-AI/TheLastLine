"""Check that a request or WebSocket handshake really came from Twilio.

Twilio signs each webhook and the Conversation Relay handshake with the
account auth token (X-Twilio-Signature). The URL must be the exact public URL
Twilio called; spike S0 confirmed the app sees it unchanged on Vercel.
"""
from __future__ import annotations

from collections.abc import Mapping

from twilio.request_validator import RequestValidator


def is_valid_signature(
    auth_token: str,
    url: str,
    params: Mapping[str, str],
    signature: str | None,
) -> bool:
    """True only for a correct signature. Missing token or signature is never valid."""
    if not auth_token or not signature:
        return False
    return RequestValidator(auth_token).validate(url, dict(params), signature)
