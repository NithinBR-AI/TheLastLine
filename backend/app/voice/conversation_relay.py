"""One Conversation Relay session: caller speech in, character speech out.

Transport-free so it can be tested without Twilio. The WebSocket route passes in:
- send:          deliver one JSON message to Conversation Relay
- respond:       (customParameters, history) -> what to say, and an optional handoff
- greeting:      (customParameters) -> the words Conversation Relay speaks as the session opens
- on_time_limit: (customParameters) -> the handoff to send when the session runs out of time
Message formats: https://www.twilio.com/docs/voice/conversationrelay/websocket-messages
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Protocol

logger = logging.getLogger(__name__)

Send = Callable[[dict], Awaitable[None]]


class TurnLike(Protocol):
    say: str | None
    handoff: dict | None


Respond = Callable[[dict[str, str], list[dict[str, str]]], Awaitable[TurnLike]]
# What happened on the line, for the call page's wiring panel. Never what anyone said.
OnEvent = Callable[[dict], None]

SECONDS_PER_CHAR = 0.07  # rough speaking pace, to let a last line play before ending the session
MAX_SPEECH_WAIT = 6.0
# Longest silence a caller gets before the fallback line, for the whole turn: model call, the
# empty-reply retry and her guard's retry together. Story probe 12: one call hung for 61.7 s.
# Normal replies take 0.5 to 3.3 s.
TURN_DEADLINE_S = 8.0
# Set in the session's parameters once the caller has said it (any detector). Stored, not inferred
# from her wording, so an interruption or a differently worded reversal cannot undo it.
# Kept only while this session object lives: in the app, a reconnect arrives on a new WebSocket and a
# new session, so the flag (and the history) start again then.
SAID_IT = "said_it"
# Likewise once she has told him the reversal, with her replies since (her ending depends on the count).
TOLD = "told"
SINCE_TOLD = "since_told"


def speech_seconds(text: str) -> float:
    return min(MAX_SPEECH_WAIT, 1.0 + SECONDS_PER_CHAR * len(text))


class RelaySession:
    def __init__(
        self,
        *,
        send: Send,
        respond: Respond,
        greeting: Callable[[dict[str, str]], str],
        on_time_limit: Callable[[dict[str, str]], dict],
        fallback_line: str,
        closing_line: str,
        clock: Callable[[], float] = time.monotonic,
        pause: Callable[[float], Awaitable[None]] = asyncio.sleep,
        turn_deadline_s: float = TURN_DEADLINE_S,
        on_event: OnEvent | None = None,
    ) -> None:
        self._on_event = on_event
        self._turn_deadline_s = turn_deadline_s
        self._send = send
        self._respond = respond
        self._greeting = greeting
        self._on_time_limit = on_time_limit
        self._fallback = fallback_line
        self._closing = closing_line
        self._clock = clock
        self._pause = pause
        self.started = clock()
        self.history: list[dict[str, str]] = []
        self.call_sid: str | None = None
        self.custom: dict[str, str] = {}
        self.ended = False
        self._generation = 0
        self._task: asyncio.Task | None = None
        self._asked_at = clock()

    # --- incoming messages -------------------------------------------------

    async def handle(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "setup":
            self.call_sid = msg.get("callSid")
            kept = {k: self.custom[k] for k in (SAID_IT, TOLD, SINCE_TOLD) if k in self.custom}
            self.custom = {str(k): str(v) for k, v in (msg.get("customParameters") or {}).items()}
            if msg.get("connectionType") == "reconnect":
                self.custom.update(kept)  # only if the reconnect reaches this same session (see SAID_IT)
            reconnect = msg.get("connectionType") == "reconnect"
            self._event(event="reconnect" if reconnect else "session", character=self.custom.get("character"))
            # Conversation Relay speaks the greeting itself (welcomeGreeting); record it as said.
            if msg.get("connectionType") != "reconnect":
                greeting = self._greeting(self.custom)
                self.history = [{"role": "assistant", "content": greeting}] if greeting else []
        elif kind == "prompt":
            if msg.get("last", True) and (msg.get("voicePrompt") or "").strip() and not self.ended:
                self._start_reply(msg["voicePrompt"].strip())
        elif kind == "interrupt":
            self._on_interrupt(msg.get("utteranceUntilInterrupt") or "")
        elif kind == "error":
            logger.warning("relay error call=%s: %s", self.call_sid, msg.get("description"))

    def _start_reply(self, caller_text: str) -> None:
        """Answer the caller. A newer prompt supersedes any reply still being generated."""
        logger.info(
            "caller turn call=%s character=%s turn=%d chars=%d",
            self.call_sid, self.custom.get("character"),
            sum(1 for m in self.history if m["role"] == "user") + 1, len(caller_text),
        )
        self.history.append({"role": "user", "content": caller_text})
        self._generation += 1
        if self._task and not self._task.done():
            self._task.cancel()
        self._asked_at = self._clock()
        self._task = asyncio.create_task(self._answer(self._generation))

    async def _answer(self, generation: int) -> None:
        late = False
        try:
            turn = await asyncio.wait_for(self._respond(dict(self.custom), list(self.history)), self._turn_deadline_s)
            say, handoff = turn.say, turn.handoff
            if getattr(turn, "said_it", False):
                self.custom[SAID_IT] = "1"
            if getattr(turn, "told", False):
                # Count her replies after the one that told him; the reply that tells him is 0.
                already = self.custom.get(TOLD) == "1"
                self.custom[SINCE_TOLD] = str(int(self.custom.get(SINCE_TOLD, "0")) + 1) if already else "0"
                self.custom[TOLD] = "1"
        except asyncio.TimeoutError:
            logger.warning("turn over %.0fs call=%s; fallback line", self._turn_deadline_s, self.call_sid)
            say, handoff = None, None
            late = True
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - one bad turn must not end the call
            logger.exception("respond failed call=%s", self.call_sid)
            say, handoff = None, None
        if generation != self._generation or self.ended:
            logger.info("reply dropped call=%s (caller spoke again, or the session ended)", self.call_sid)
            return  # the caller spoke again, or the session closed, while we waited
        fallback = not say and not handoff
        say = say or (None if handoff else self._fallback)
        self._event(event="reply", character=self.custom.get("character"),
                    seconds=round(self._clock() - self._asked_at, 1), fallback=fallback, late=late)
        if handoff:
            await self._finish(say, handoff)
            return
        self.history.append({"role": "assistant", "content": say})
        await self._send({"type": "text", "token": say, "last": True})

    def _on_interrupt(self, heard: str) -> None:
        """Keep only what the caller actually heard of the last reply."""
        for msg in reversed(self.history):
            if msg["role"] == "assistant":
                msg["content"] = heard.strip()
                break
        self.history = [m for m in self.history if m["content"]]
        self._event(event="interrupt", character=self.custom.get("character"), heard_chars=len(heard.strip()))

    # --- ending ------------------------------------------------------------

    async def _finish(self, last_line: str | None, handoff: dict) -> None:
        """Say a last line the caller cannot talk over, let it play, then end with a handoff."""
        if self.ended:
            return
        self.ended = True
        if last_line:
            self.history.append({"role": "assistant", "content": last_line})
            await self._send({"type": "text", "token": last_line, "last": True, "interruptible": False})
            # Unverified whether `end` waits for queued speech; give the line time to play.
            await self._pause(speech_seconds(last_line))
        logger.info(
            "session end call=%s character=%s after %.1fs reason=%s next=%s",
            self.call_sid, self.custom.get("character"), self.elapsed(), handoff.get("reason"), handoff.get("next"),
        )
        self._event(event="handoff", character=self.custom.get("character"), reason=handoff.get("reason"),
                    next=handoff.get("next"), uninterruptible=bool(last_line))
        await self._send({"type": "end", "handoffData": json.dumps(handoff)})

    def _event(self, **data) -> None:
        if self._on_event is None:
            return
        try:
            self._on_event(data)
        except Exception as exc:  # noqa: BLE001 - the wiring panel must never affect the call
            logger.warning("wiring event failed call=%s: %s", self.call_sid, type(exc).__name__)

    def elapsed(self) -> float:
        return self._clock() - self.started

    async def end_for_time(self) -> None:
        """Close before the host's socket limit."""
        if self.ended:
            return
        self.cancel()
        await self._finish(self._closing, self._on_time_limit(dict(self.custom)))

    def cancel(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()

    async def wait_idle(self) -> None:
        """For tests: wait for any reply in progress."""
        if self._task:
            try:
                await self._task
            except asyncio.CancelledError:
                pass
