"""One turn of a conversation: ask the character's model, read its reply, decide what happens.

Transport-free. The WebSocket route (and the practice line) supply the model call.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.characters import registry
from app.engine import guards, story
from app.engine.llm import speakable

logger = logging.getLogger(__name__)

# (system prompt, history) -> raw model text, or None on failure
ModelCall = Callable[[str, list[dict[str, str]]], Awaitable[str | None]]

NO_LINES_LINE = "There are no lines left to give you."
RETRIES = 1


@dataclass(frozen=True)
class ParsedReply:
    say: str
    connect: str | None = None
    end_call: bool = False
    hang_up: bool = False
    he_said_it: bool = False  # her reading of his last line (passenger only)


@dataclass(frozen=True)
class Turn:
    """What to say, and the handoff to send afterwards (None: the session continues)."""
    say: str | None
    handoff: dict | None = None
    said_it: bool = False  # she now treats him as having said it; the session stores this
    told: bool = False     # she has now told him the reversal (this turn or before); the session stores this


_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def parse_reply(raw: str | None) -> ParsedReply | None:
    """Read the model's JSON reply. None if there is nothing sayable in it."""
    if not raw:
        return None
    text = raw.strip()
    try:
        data = json.loads(text)
    except ValueError:
        m = _OBJECT.search(text)  # tolerate code fences or stray text around the object
        try:
            data = json.loads(m.group(0)) if m else None
        except ValueError:
            data = None
    if not isinstance(data, dict):
        return None
    say = speakable(str(data.get("say") or ""))
    connect = data.get("connect")
    return ParsedReply(
        say=say,
        connect=connect if isinstance(connect, str) else None,
        end_call=data.get("end_call") is True,
        hang_up=data.get("hang_up") is True,
        he_said_it=data.get("he_said_it") is True,
    )


def session_parts(custom: dict[str, str]) -> tuple[str, story.CallState]:
    """Character and state for a session, from the setup message's customParameters."""
    key = custom.get("character")
    if key not in registry.CHARACTERS:
        key = registry.OPERATOR
    return key, story.CallState.from_param(custom.get("state"))


def greeting(custom: dict[str, str]) -> str:
    key, state = session_parts(custom)
    return story.greeting_for(key, state)


def time_limit_handoff(custom: dict[str, str]) -> dict:
    """At the session time limit: a connected character hands back to Elias; Elias ends the call."""
    key, state = session_parts(custom)
    if key == registry.OPERATOR:
        return story.handoff(None, state, "time_limit")
    return story.handoff(registry.OPERATOR, story.returned(state, key), "time_limit")


async def respond(custom: dict[str, str], history: list[dict[str, str]], model_call: ModelCall) -> Turn:
    key, state = session_parts(custom)
    base = registry.system_prompt(key, story.context_for(key, state))
    system = base
    admitted = False
    told = False
    if key == "passenger":
        admitted = custom.get("said_it") == "1" or guards.caller_has_admitted(history)
        # Stored by the session, so talking over her cannot undo it (live call, 23:11).
        told = custom.get("told") == "1" or guards.she_has_told_him(history)
        since = int(custom["since_told"]) if custom.get("since_told", "").isdigit() else None
        # What she may know depends on what he has said.
        system = base + (guards.reversal_note(history, told=told, since=since) if admitted
                         else guards.her_stage_note(history))
    reply = None
    for _ in range(1 + RETRIES):  # about 1 reply in 40 is empty or unreadable; one retry clears most
        reply = parse_reply(await model_call(system, history))
        if reply is not None and (reply.say or reply.connect or reply.end_call or reply.hang_up):
            break
    if reply is None:
        return Turn(None)

    if key == registry.OPERATOR:
        if reply.connect is not None:
            asked = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
            connected = story.connect(state, reply.connect, asked)
            if connected is not None:
                say = story.true_line_words(reply.say, connected.lines_used) if reply.say else None
                return Turn(say or None, story.handoff(reply.connect, connected, "connect"))
            if state.lines_left <= 0:
                return Turn(NO_LINES_LINE)
            logger.warning("elias asked to connect to unknown destination %r", reply.connect)
        if reply.end_call:
            return Turn(reply.say or None, story.handoff(None, state, "caller_done"))
        return Turn(reply.say or None)

    if key == "passenger" and not admitted and reply.he_said_it:
        # The code missed his guess but she heard it (speech recognition garbles it). Ask again with
        # what she may now tell him; that reply is allowed to say what he did.
        logger.info("guess heard by her, not by the patterns; asking again with the reversal")
        system = base + guards.reversal_note(history, now=True)
        again = parse_reply(await model_call(system, history))
        if again is not None and again.say:
            reply, admitted = again, True
        else:
            system = base + guards.her_stage_note(history)  # no usable reply: carry on as before the guess

    def broken_now(text: str) -> list[guards.Rule]:
        # Once he has said it (by any detector), she may say what he did; the other rules still hold.
        return [r for r in guards.broken_rules(text, history) if not (admitted and r.name == "says what he did")]

    if key == "passenger" and reply.say:
        broken = broken_now(reply.say)
        if broken:
            # Her rules: ask once more with a correction; then remove what still breaks them.
            retry = parse_reply(await model_call(system + guards.correction_note(broken), history))
            if retry is not None and retry.say and not broken_now(retry.say):
                reply = retry
            else:
                turn_number = sum(1 for m in history if m["role"] == "user")
                still = broken_now(reply.say)
                reply = ParsedReply(say=guards.strip_broken(reply.say, still, turn_number), hang_up=reply.hang_up)

    if key == "passenger" and admitted and reply.say and not told \
            and not guards.tells_him(reply.say):
        # Safety net (v9 run 15): he has said it, and this reply would not tell him. Ask once more.
        logger.info("reversal missing after the guess; asking again")
        again = parse_reply(await model_call(system + guards.TELL_HIM_NOW, history))
        if again is not None and again.say and guards.tells_him(again.say) and not broken_now(again.say):
            reply = again

    if key == "passenger" and reply.hang_up and guards.bare_goodbye(reply.say):
        # Her last words carry one image, never a bare goodbye (v9 run). Ask once more; keep the hang-up.
        again = parse_reply(await model_call(system + guards.LAST_LINE_NOW, history))
        if again is not None and again.say and not guards.bare_goodbye(again.say) and not broken_now(again.say):
            reply = ParsedReply(say=again.say, hang_up=True)

    told_now = key == "passenger" and admitted and (told or guards.tells_him(reply.say))
    if reply.hang_up:
        return Turn(reply.say or None, story.handoff(registry.OPERATOR, story.returned(state, key), "hang_up"),
                    said_it=admitted, told=told_now)
    return Turn(reply.say or None, said_it=admitted, told=told_now)
