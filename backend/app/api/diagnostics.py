"""Spike S0 diagnostics: an HTTP and WebSocket endpoint that report what the server sees.

Mounted only when ENABLE_DIAGNOSTICS=true. Used to check, on the deployed host:
- that WebSocket connections are accepted over wss:// and how long they live,
- which URL the app sees for a request (Twilio signature validation depends on it),
- that custom headers and query parameters reach the app (X-Twilio-Signature must),
- whether connections land on the same function instance.

Only a fixed list of header values is echoed back. Cookies, authorization and
client IP addresses are never returned.
"""
from __future__ import annotations

import json
import logging
import time
import uuid

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/diag", tags=["diagnostics"])

INSTANCE_ID = uuid.uuid4().hex[:12]
STARTED_AT = time.time()
MAX_MESSAGE_BYTES = 4096

# Header values that are safe and useful to echo. Everything else is reported by name only.
ECHO_HEADERS = (
    "host",
    "x-forwarded-proto",
    "x-forwarded-host",
    "x-forwarded-port",
    "x-vercel-id",
    "x-probe-header",
    "upgrade",
    "connection",
)
NEVER_LIST = {"cookie", "authorization", "x-forwarded-for", "x-real-ip", "x-vercel-forwarded-for"}


def describe(url: str, headers, query) -> dict:
    """What the server sees for a request. Shared by the HTTP and WebSocket routes."""
    names = sorted({k.lower() for k in headers.keys()} - NEVER_LIST)
    return {
        "instance": INSTANCE_ID,
        "instance_age_s": round(time.time() - STARTED_AT, 3),
        "url": url,
        "headers": {h: headers.get(h) for h in ECHO_HEADERS if headers.get(h) is not None},
        "header_names": names,
        "query": dict(query),
    }


@router.get("/request")
async def request_info(request: Request) -> dict:
    return describe(str(request.url), request.headers, request.query_params)


@router.websocket("/ws")
async def echo(websocket: WebSocket) -> None:
    await websocket.accept()
    opened = time.monotonic()
    hello = {"type": "hello", **describe(str(websocket.url), websocket.headers, websocket.query_params)}
    await websocket.send_text(json.dumps(hello))
    messages = 0
    try:
        while True:
            text = await websocket.receive_text()
            messages += 1
            if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
                await websocket.close(code=1009, reason="message too large")
                return
            reply = _reply(text, time.monotonic() - opened)
            await websocket.send_text(reply)
    except WebSocketDisconnect as exc:
        logger.info(
            "diag ws closed instance=%s code=%s after=%.1fs messages=%d",
            INSTANCE_ID, exc.code, time.monotonic() - opened, messages,
        )


def _reply(text: str, elapsed: float) -> str:
    """Answer {"type": "ping", "n": ...} with a pong; echo anything else unchanged."""
    try:
        msg = json.loads(text)
    except ValueError:
        return text
    if isinstance(msg, dict) and msg.get("type") == "ping":
        return json.dumps({
            "type": "pong",
            "n": msg.get("n"),
            "server_elapsed_s": round(elapsed, 3),
            "instance": INSTANCE_ID,
        })
    return text
