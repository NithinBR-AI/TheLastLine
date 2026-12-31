"""Calling routes.

Flow: the call page asks /token for a Voice SDK token, the browser places a call to our
TwiML App, Twilio requests /twiml, which starts Elias's Conversation Relay session on /relay.
Each session ends with a handoff; Twilio then requests /twiml/after, which starts the next
character's session or hangs up.
"""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from twilio.jwt.access_token import AccessToken
from twilio.jwt.access_token.grants import VoiceGrant

from app.characters import registry
from app.config import Settings, get_settings
from app.engine import story, turns
from app.engine.llm import complete
from app.security.twilio_validation import is_valid_signature
from app.voice import call_messages, twiml
from app.voice.conversation_relay import RelaySession

logger = logging.getLogger(__name__)

router = APIRouter()

STATIC = Path(__file__).resolve().parents[1] / "static"
TOKEN_TTL_SECONDS = 600
XML = "application/xml"


def _signed(settings: Settings, url: str, params: dict, signature: str | None) -> bool:
    if settings.allow_unsigned_local:
        return True
    return is_valid_signature(settings.twilio_auth_token, url, params, signature)


def session_twiml(request: Request, settings: Settings, session: story.NextSession) -> str:
    """TwiML that starts one character's Conversation Relay session."""
    relay_scheme = "wss" if request.url.scheme == "https" else "ws"
    character = registry.get(session.character)
    sound = story.sound_for(session.character, session.state)
    play_url = str(request.url.replace(path=f"/static/sounds/{sound}", query="")) if sound else ""
    return twiml.connect_relay(
        relay_url=str(request.url.replace(scheme=relay_scheme, path="/relay", query="")),
        action_url=str(request.url.replace(path="/twiml/after", query="")),
        greeting=story.greeting_for(session.character, session.state),
        tts_provider=settings.tts_provider,
        tts_language=settings.tts_language,
        hints=", ".join(registry.SPEECH_HINTS),
        transcription_provider=registry.TRANSCRIPTION_PROVIDER,
        speech_model=registry.SPEECH_MODEL,
        voice=getattr(settings, character.voice_setting),
        parameters={"character": session.character, "state": session.state.to_param()},
        play_url=play_url,
    )


# --- browser page and token -------------------------------------------------

@router.get("/", include_in_schema=False)
async def home() -> RedirectResponse:
    """The bare address is what people open; send them to the call page."""
    return RedirectResponse("/call", status_code=307)


@router.get("/call", include_in_schema=False)
async def call_page() -> FileResponse:
    return FileResponse(STATIC / "call.html", media_type="text/html", headers={"Cache-Control": "no-cache"})


class TokenRequest(BaseModel):
    code: str = Field(min_length=1, max_length=128)


@router.post("/token")
async def token(body: TokenRequest) -> dict:
    s = get_settings()
    if not s.browser_calling_configured:
        raise HTTPException(status_code=503, detail="Calling is not configured.")
    if not hmac.compare_digest(body.code.encode(), s.call_access_code.encode()):
        raise HTTPException(status_code=401, detail="Wrong access code.")
    jwt = AccessToken(
        s.twilio_account_sid,
        s.twilio_api_key_sid,
        s.twilio_api_key_secret,
        identity=f"caller-{uuid.uuid4().hex[:12]}",
        ttl=TOKEN_TTL_SECONDS,
    )
    jwt.add_grant(VoiceGrant(outgoing_application_sid=s.twilio_twiml_app_sid, incoming_allow=False))
    return {"token": jwt.to_jwt(), "ttl": TOKEN_TTL_SECONDS}


# --- TwiML webhooks ---------------------------------------------------------

@router.post("/twiml")
async def start_call(request: Request) -> Response:
    s = get_settings()
    params = dict(await request.form())
    if not _signed(s, str(request.url), params, request.headers.get("x-twilio-signature")):
        raise HTTPException(status_code=403, detail="Invalid signature.")
    return Response(content=session_twiml(request, s, story.first_session()), media_type=XML)


@router.post("/twiml/after")
async def after_session(request: Request) -> Response:
    """A session ended. Start the next one from its handoff, or hang up."""
    s = get_settings()
    params = dict(await request.form())
    if not _signed(s, str(request.url), params, request.headers.get("x-twilio-signature")):
        raise HTTPException(status_code=403, detail="Invalid signature.")
    nxt = story.next_session(params.get("HandoffData"))
    logger.info(
        "relay session ended call=%s status=%s duration=%s next=%s",
        params.get("CallSid"), params.get("SessionStatus"), params.get("SessionDuration"),
        nxt.character if nxt else "hangup",
    )
    body = session_twiml(request, s, nxt) if nxt else twiml.hangup()
    return Response(content=body, media_type=XML)


# --- Conversation Relay WebSocket -------------------------------------------

@router.websocket("/relay")
async def relay(ws: WebSocket) -> None:
    s = get_settings()
    if not _signed(s, str(ws.url), {}, ws.headers.get("x-twilio-signature")):
        await ws.close(code=1008)
        return
    await ws.accept()

    async def send(message: dict) -> None:
        await ws.send_text(json.dumps(message))

    async def model_call(system: str, history: list[dict[str, str]]) -> str | None:
        result = await asyncio.to_thread(
            complete, s.llm_model, system, history, temperature=0.7, max_tokens=200, json_mode=True,
        )
        if result.error:
            logger.warning("llm error: %s", result.error)
            return None
        return result.text

    async def respond(custom: dict[str, str], history: list[dict[str, str]]) -> turns.Turn:
        turn = await turns.respond(custom, history, model_call)
        if s.log_transcripts:  # LOG_TRANSCRIPTS: off by default, so callers' words are kept only when it is turned on
            heard = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
            logger.info("transcript call=%s character=%s caller=%r reply=%r handoff=%s",
                        session.call_sid, custom.get("character"), heard, turn.say,
                        turn.handoff.get("next") if turn.handoff else None)
        return turn

    sender = (
        call_messages.twilio_sender(s.twilio_account_sid, s.twilio_api_key_sid, s.twilio_api_key_secret)
        if s.twilio_account_sid and s.twilio_api_key_sid and s.twilio_api_key_secret else None
    )
    updates: set[asyncio.Task] = set()  # keep references so pending sends are not garbage-collected

    def page_sender() -> call_messages.Sender | None:
        """Updates for the call page go only to a browser caller; a phone call has no page."""
        return sender if call_messages.has_page(session.caller) else None

    def background(coro) -> None:
        task = asyncio.create_task(coro)
        updates.add(task)
        task.add_done_callback(updates.discard)

    def on_event(event: dict) -> None:
        # The wiring panel on the caller's page. A session start also names its voice.
        if event.get("event") == "session" and event.get("character") in registry.CHARACTERS:
            event = {**event, "provider": s.tts_provider, "language": s.tts_language,
                     "voice": getattr(s, registry.get(event["character"]).voice_setting) or "default"}
        background(call_messages.send_wire(session.call_sid, event, page_sender()))

    session = RelaySession(
        on_event=on_event,
        send=send,
        respond=respond,
        greeting=turns.greeting,
        on_time_limit=turns.time_limit_handoff,
        fallback_line=registry.FALLBACK_LINE,
        closing_line=registry.CLOSING_LINE,
    )

    async def time_limit() -> None:
        await asyncio.sleep(s.max_session_seconds)
        logger.info(
            "time limit reached call=%s character=%s after %.1fs (limit %ss)",
            session.call_sid, session.custom.get("character"), session.elapsed(), s.max_session_seconds,
        )
        await session.end_for_time()

    timer: asyncio.Task | None = None
    try:
        while True:
            raw = await ws.receive_text()
            try:
                message = json.loads(raw)
            except ValueError:
                logger.warning("non-JSON relay message ignored")
                continue
            await session.handle(message)
            if message.get("type") == "setup":
                # Move the switchboard on the caller's page, in the background so the call never waits.
                background(call_messages.send_switchboard(session.call_sid, session.custom, page_sender()))
            # The clock starts once setup says who is on the line, so a time-out knows where to hand back.
            if timer is None and message.get("type") == "setup":
                logger.info(
                    "session start call=%s character=%s limit=%ss",
                    session.call_sid, session.custom.get("character"), s.max_session_seconds,
                )
                timer = asyncio.create_task(time_limit())
    except WebSocketDisconnect:
        pass
    finally:
        if timer:
            timer.cancel()
        session.cancel()
        logger.info("relay closed call=%s after %.1fs", session.call_sid, session.elapsed())
