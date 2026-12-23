"""One turn of a conversation: ask the character's model, read its reply, decide what happens.

Transport-free. The WebSocket route (and the practice line) supply the model call.
Her turns follow the stage machine in engine/her.py.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.characters import registry
from app.engine import guards, her, story
from app.engine.llm import speakable

logger = logging.getLogger(__name__)

# (system prompt, history) -> raw model text, or None on failure
ModelCall = Callable[[str, list[dict[str, str]]], Awaitable[str | None]]

NO_LINES_LINE = "There are no lines left to give you."
KEPT_ON = "kept_on"  # the session keeps this once Elias has been stopped from ending a call with lines left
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
    # Call state the session keeps for the rest of this conversation (her stage: told_at).
    carry: dict[str, str] | None = None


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


def asked_line(history: list[dict[str, str]]) -> str:
    """The caller's latest line."""
    return next((m["content"] for m in reversed(history) if m["role"] == "user"), "")


def carry_into(custom: dict[str, str], turn: Turn) -> dict[str, str]:
    """The session's parameters after this turn, as a relay session keeps them. For callers that play turns
    without a relay session (scripts/story_probe.py); the session itself also remembers what was carried
    for a reconnect, so it merges in place (voice/conversation_relay.py)."""
    return {**custom, **(turn.carry or {})}


async def _reply(system: str, history: list[dict[str, str]], model_call: ModelCall) -> ParsedReply | None:
    for _ in range(1 + RETRIES):  # about 1 reply in 40 is empty or unreadable; one retry clears most
        reply = parse_reply(await model_call(system, history))
        if reply is not None and (reply.say or reply.connect or reply.end_call or reply.hang_up):
            return reply
    return None


async def respond(custom: dict[str, str], history: list[dict[str, str]], model_call: ModelCall) -> Turn:
    key, state = session_parts(custom)
    base = registry.system_prompt(key, story.context_for(key, state))
    if key == "passenger":
        return await _her_turn(custom, state, history, model_call, base)

    reply = await _reply(base, history, model_call)
    if reply is None:
        return Turn(None)

    if key == registry.OPERATOR:
        if reply.connect is not None:
            asked = asked_line(history)
            connected = story.connect(state, reply.connect, asked)
            if connected is not None:
                say = story.true_line_words(reply.say, connected.lines_used) if reply.say else None
                return Turn(say or None, story.handoff(reply.connect, connected, "connect"))
            if state.lines_left <= 0:
                return Turn(NO_LINES_LINE)
            logger.warning("elias asked to connect to unknown destination %r", reply.connect)
        # Asked for a witness by name, misheard or not ("contractor", "station master"), and Elias did not connect.
        named = story.asked_by_name(asked_line(history)) if not reply.end_call else None
        if named is not None:
            connected = story.connect(state, named, asked_line(history))
            if connected is not None:
                return Turn(story.connect_line(named, connected.lines_used), story.handoff(named, connected, "connect"))
        # The app owns the line count (story probe 2026-12-16: "No lines left." with one free, and an early
        # end of the call). No retry: it doubles the wait on a voice call; the fixed line says the true count.
        if reply.end_call:
            if state.lines_left > 0 and not her.says_goodbye(history) and not custom.get(KEPT_ON):
                # Once per session: a caller who wants to go ("that's all, thanks") can still leave next turn.
                return Turn(story.free_lines_line(state), carry={KEPT_ON: "1"})
            return Turn(reply.say or None, story.handoff(None, state, "caller_done"))
        if state.lines_left > 0 and story.claims_no_lines(reply.say):
            return Turn(story.free_lines_line(state))
        return Turn(reply.say or None)

    if reply.hang_up:
        return Turn(reply.say or None, story.handoff(registry.OPERATOR, story.returned(state, key), "hang_up"))
    return Turn(reply.say or None)


# --- her turns: the stage machine (engine/her.py) -------------------------------

async def _her_turn(custom: dict[str, str], state: story.CallState, history: list[dict[str, str]],
                    model_call: ModelCall, base: str) -> Turn:
    n = her.his_turns(history)
    told_at = her.told_at(custom)
    back = story.handoff(registry.OPERATOR, story.returned(state, "passenger"), "hang_up")

    if told_at is not None:
        # After the telling: two replies of her own, then the fixed closing. His goodbye closes it early.
        if n - told_at >= her.CLOSE_AFTER or her.says_goodbye(history):
            reason = her.REASON + " " if her.reason_due(history) else ""
            return Turn(reason + her.closing_for(state), back)
        system = base + her.block("after")
        reply = await _reply(system, history, model_call)
        if reply is None:
            return Turn(None)
        if reply.hang_up:
            return Turn(her.closing_for(state), back)
        return Turn(await _guarded(reply.say, history, system, model_call, told=True) or None)

    if guards.guessed(history):
        return _tell(n)
    if her.says_goodbye(history) and n <= her.HINT_AT_TURN:
        # He gives up before the guess and before the hint: the hint is her last word, then she hangs up.
        return Turn(her.LAST_HINT, back)
    if n == her.HINT_AT_TURN:
        return Turn(her.LAST_HINT)
    if n == her.ASK_AT_TURN:
        return Turn(her.ASK)

    system = base + her.block("before")
    reply = await _reply(system, history, model_call)
    if reply is None:
        return Turn(None)
    if reply.he_said_it:
        # Speech recognition garbles the guess ("Was it me?" arrived as "Oh, with me?"); she heard it.
        logger.info("guess heard by her, not by the patterns")
        return _tell(n)
    say = await _guarded(reply.say, history, system, model_call, told=False)
    if reply.hang_up:
        return Turn(say or None, back)
    return Turn(say or None)


def _tell(turn: int) -> Turn:
    """The reversal: fixed, said the moment the guess is heard, and stored so nothing can undo it."""
    return Turn(her.reversal(turn), carry={her.TOLD_AT: str(turn)})


async def _guarded(say: str, history: list[dict[str, str]], system: str, model_call: ModelCall,
                   *, told: bool) -> str:
    """Her rules: ask once more with a correction; then remove what still breaks them."""
    broken = guards.broken_rules(say, told)
    if not broken:
        return say
    retry = parse_reply(await model_call(system + guards.correction_note(broken), history))
    if retry is not None and retry.say and not guards.broken_rules(retry.say, told):
        return retry.say
    return guards.strip_broken(say, broken, her.his_turns(history))
