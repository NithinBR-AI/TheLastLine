"""RelaySession: the turn logic of one Conversation Relay session, without Twilio."""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

import pytest

from app.voice.conversation_relay import RelaySession, speech_seconds


@dataclass
class T:
    say: str | None
    handoff: dict | None = None


class Harness:
    def __init__(self, turns=None, delay=0.0, raise_on=None):
        self.sent: list[dict] = []
        self.calls: list[tuple[dict, list[dict]]] = []
        self.pauses: list[float] = []
        self.events: list[dict] = []
        self._turns = list(turns or [T("Reply one."), T("Reply two."), T("Reply three.")])
        self._delay = delay
        self._raise_on = raise_on
        self.now = 100.0

    async def send(self, message):
        self.sent.append(message)

    async def respond(self, custom, history):
        self.calls.append((dict(custom), [dict(m) for m in history]))
        turn = self._turns.pop(0) if self._turns else T(None)
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._raise_on is not None and len(self.calls) == self._raise_on:
            raise RuntimeError("model down")
        return turn

    async def pause(self, seconds):
        self.pauses.append(seconds)

    def session(self, greeting="Exchange.", **extra):
        extra.setdefault("on_event", self.events.append)
        return RelaySession(
            **extra,
            send=self.send,
            respond=self.respond,
            greeting=lambda custom: greeting,
            on_time_limit=lambda custom: {"next": None, "reason": "time_limit", "who": custom.get("character")},
            fallback_line="FALLBACK",
            closing_line="CLOSING",
            clock=lambda: self.now,
            pause=self.pause,
        )


def setup_msg(character="elias", **extra):
    return {"type": "setup", "callSid": "CA1", "customParameters": {"character": character, "state": "{}"}, **extra}


def prompt(text, last=True):
    return {"type": "prompt", "voicePrompt": text, "lang": "en-US", "last": last}


async def test_setup_records_call_parameters_and_greeting():
    h = Harness()
    s = h.session(greeting="Conductor speaking.")
    await s.handle(setup_msg("conductor"))
    assert s.call_sid == "CA1"
    assert s.custom == {"character": "conductor", "state": "{}"}
    assert s.history == [{"role": "assistant", "content": "Conductor speaking."}]


async def test_reconnect_setup_keeps_the_history():
    h = Harness()
    s = h.session()
    await s.handle(setup_msg())
    await s.handle(prompt("Hello"))
    await s.wait_idle()
    before = list(s.history)
    await s.handle(setup_msg(connectionType="reconnect", reconnectAttempt=1))
    assert s.history == before


async def test_prompt_gets_one_spoken_reply_with_history_and_parameters():
    h = Harness()
    s = h.session()
    await s.handle(setup_msg())
    await s.handle(prompt("I'm looking for someone."))
    await s.wait_idle()
    assert h.sent == [{"type": "text", "token": "Reply one.", "last": True}]
    custom, history = h.calls[0]
    assert custom["character"] == "elias"
    assert history == [
        {"role": "assistant", "content": "Exchange."},
        {"role": "user", "content": "I'm looking for someone."},
    ]


@pytest.mark.parametrize("msg", [prompt("partial", last=False), prompt("   "), {"type": "prompt"}])
async def test_partial_or_empty_prompts_are_ignored(msg):
    h = Harness()
    s = h.session()
    await s.handle(msg)
    await s.wait_idle()
    assert h.sent == [] and h.calls == []


async def test_failed_or_empty_reply_uses_the_fallback_line():
    h = Harness(turns=[T(None), T("unused")], raise_on=2)
    s = h.session()
    await s.handle(prompt("one"))
    await s.wait_idle()
    await s.handle(prompt("two"))
    await s.wait_idle()
    assert [m["token"] for m in h.sent] == ["FALLBACK", "FALLBACK"]


async def test_a_turn_past_the_deadline_gets_the_fallback_line():
    # Story probe 12: a hung model call left 61.7 s of silence. The caller hears the fallback instead.
    h = Harness(turns=[T("too late")], delay=0.2)
    s = h.session(turn_deadline_s=0.05)
    await s.handle(prompt("hello"))
    await s.wait_idle()
    assert [m["token"] for m in h.sent] == ["FALLBACK"]
    assert s.history[-1] == {"role": "assistant", "content": "FALLBACK"}


async def test_a_turn_inside_the_deadline_is_unaffected():
    h = Harness(turns=[T("in time")], delay=0.01)
    s = h.session(turn_deadline_s=1.0)
    await s.handle(prompt("hello"))
    await s.wait_idle()
    assert [m["token"] for m in h.sent] == ["in time"]


def test_the_default_deadline_and_client_keep_silence_short(monkeypatch):
    from app.engine import llm
    from app.voice import conversation_relay

    assert conversation_relay.TURN_DEADLINE_S <= 10
    monkeypatch.setenv("MANTLE_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("MANTLE_API_KEY", "test")
    monkeypatch.setattr(llm, "_client", None)
    client = llm._get_client()
    # Two attempts (one retry) must fit inside the turn deadline; the SDK must not retry on its own.
    assert client.max_retries == 0
    assert 2 * client.timeout <= conversation_relay.TURN_DEADLINE_S + 2


async def test_a_newer_prompt_supersedes_a_reply_in_progress():
    h = Harness(turns=[T("stale"), T("fresh")], delay=0.05)
    s = h.session()
    await s.handle(prompt("first"))
    await asyncio.sleep(0.01)
    await s.handle(prompt("second"))
    await s.wait_idle()
    assert [m["token"] for m in h.sent] == ["fresh"]


async def test_handoff_says_the_line_uninterruptibly_waits_then_ends():
    h = Harness(turns=[T("Putting you through.", {"next": "conductor", "state": "{}", "reason": "connect"})])
    s = h.session()
    await s.handle(prompt("The person who was supposed to be on the train."))
    await s.wait_idle()
    assert h.sent[0] == {"type": "text", "token": "Putting you through.", "last": True, "interruptible": False}
    assert h.sent[1]["type"] == "end"
    assert json.loads(h.sent[1]["handoffData"]) == {"next": "conductor", "state": "{}", "reason": "connect"}
    assert h.pauses == [speech_seconds("Putting you through.")]
    assert s.ended


async def test_handoff_without_a_line_ends_without_speaking():
    h = Harness(turns=[T(None, {"next": None, "reason": "caller_done"})])
    s = h.session()
    await s.handle(prompt("Goodbye."))
    await s.wait_idle()
    assert [m["type"] for m in h.sent] == ["end"]
    assert h.pauses == []


async def test_prompts_after_the_session_ends_are_ignored():
    h = Harness(turns=[T("Bye.", {"next": None}), T("never")])
    s = h.session()
    await s.handle(prompt("Goodbye."))
    await s.wait_idle()
    await s.handle(prompt("Wait!"))
    await s.wait_idle()
    assert len(h.calls) == 1


async def test_interrupt_keeps_only_what_the_caller_heard():
    h = Harness(turns=[T("She never boarded the train that night.")])
    s = h.session()
    await s.handle(prompt("Who?"))
    await s.wait_idle()
    await s.handle({"type": "interrupt", "utteranceUntilInterrupt": "She never", "durationUntilInterruptMs": 400})
    assert s.history[-1] == {"role": "assistant", "content": "She never"}


async def test_interrupt_before_anything_heard_drops_the_reply():
    h = Harness()
    s = h.session(greeting="")
    await s.handle(setup_msg())
    await s.handle(prompt("Hello"))
    await s.wait_idle()
    await s.handle({"type": "interrupt", "utteranceUntilInterrupt": ""})
    assert s.history == [{"role": "user", "content": "Hello"}]


async def test_end_for_time_uses_the_time_limit_handoff_once():
    h = Harness()
    s = h.session()
    await s.handle(setup_msg("stationmaster"))
    await s.end_for_time()
    await s.end_for_time()
    assert h.sent[0] == {"type": "text", "token": "CLOSING", "last": True, "interruptible": False}
    assert json.loads(h.sent[1]["handoffData"]) == {"next": None, "reason": "time_limit", "who": "stationmaster"}
    assert len(h.sent) == 2


async def test_no_reply_is_spoken_after_the_session_ends():
    h = Harness(turns=[T("late")], delay=0.05)
    s = h.session()
    await s.handle(prompt("hello"))
    await s.end_for_time()
    await asyncio.sleep(0.08)
    assert [m.get("token") for m in h.sent if m["type"] == "text"] == ["CLOSING"]


def test_speech_wait_grows_with_length_and_is_capped():
    assert speech_seconds("Hi.") < speech_seconds("A much longer line than that one.")
    assert speech_seconds("x" * 1000) == 6.0


async def test_elapsed_uses_the_clock():
    h = Harness()
    s = h.session()
    h.now += 12.5
    assert s.elapsed() == 12.5


async def test_error_and_unknown_messages_do_not_crash():
    h = Harness()
    s = h.session()
    await s.handle({"type": "error", "description": "boom"})
    await s.handle({"type": "dtmf", "digit": "1"})
    await s.handle({"type": "mystery"})
    assert h.sent == []


# --- the guess is stored in the session ------------------------------------------

@dataclass
class Said:
    say: str | None
    handoff: dict | None = None
    said_it: bool = False


async def test_once_a_turn_reports_the_guess_later_turns_carry_it():
    h = Harness(turns=[Said("Yes. It was for you.", said_it=True), Said("I know.")])
    s = h.session()
    await s.handle(setup_msg("passenger"))
    await s.handle(prompt("Oh, with me?"))
    await s.wait_idle()
    await s.handle(prompt("I'm sorry."))
    await s.wait_idle()
    assert "said_it" not in h.calls[0][0] and h.calls[1][0].get("said_it") == "1"


async def test_a_reconnect_keeps_the_stored_guess_and_a_new_session_does_not():
    h = Harness(turns=[Said("Yes.", said_it=True), Said("x"), Said("y")])
    s = h.session()
    await s.handle(setup_msg("passenger"))
    await s.handle(prompt("Was it me?"))
    await s.wait_idle()
    await s.handle(setup_msg("passenger", connectionType="reconnect", reconnectAttempt=1))
    assert s.custom.get("said_it") == "1"
    await s.handle(setup_msg("elias"))
    assert "said_it" not in s.custom


# --- events for the wiring panel ------------------------------------------------

async def test_a_session_start_is_an_event():
    h = Harness()
    s = h.session()
    await s.handle(setup_msg("conductor"))
    await s.handle(setup_msg("conductor", connectionType="reconnect", reconnectAttempt=1))
    assert h.events == [{"event": "session", "character": "conductor"}, {"event": "reconnect", "character": "conductor"}]


async def test_each_reply_reports_how_long_it_took():
    h = Harness(turns=[T("Reply one."), T(None)])
    s = h.session()
    await s.handle(setup_msg())
    h.now = 100.0
    await s.handle(prompt("one"))
    h.now = 100.9
    await s.wait_idle()
    await s.handle(prompt("two"))
    await s.wait_idle()
    replies = [e for e in h.events if e["event"] == "reply"]
    assert replies[0] == {"event": "reply", "character": "elias", "seconds": 0.9, "fallback": False, "late": False}
    assert replies[1]["fallback"] is True and replies[1]["late"] is False


async def test_a_reply_past_the_deadline_is_reported_as_late():
    h = Harness(turns=[T("too late")], delay=0.2)
    s = h.session(turn_deadline_s=0.05)
    await s.handle(prompt("hello"))
    await s.wait_idle()
    assert [e for e in h.events if e["event"] == "reply"][0]["late"] is True


async def test_an_interruption_reports_only_how_much_was_heard():
    h = Harness()
    s = h.session()
    await s.handle(setup_msg())
    await s.handle(prompt("one"))
    await s.wait_idle()
    await s.handle({"type": "interrupt", "utteranceUntilInterrupt": "Reply"})
    assert h.events[-1] == {"event": "interrupt", "character": "elias", "heard_chars": 5}


async def test_a_handoff_reports_where_and_that_the_last_line_could_not_be_talked_over():
    h = Harness(turns=[T("Putting you through.", {"next": "conductor", "reason": "connect"})])
    s = h.session()
    await s.handle(setup_msg())
    await s.handle(prompt("The conductor."))
    await s.wait_idle()
    assert h.events[-1] == {"event": "handoff", "character": "elias", "reason": "connect", "next": "conductor", "uninterruptible": True}


async def test_a_failing_wiring_panel_never_affects_the_call():
    def broken(event):
        raise RuntimeError("panel down")

    h = Harness(turns=[T("Reply one.")])
    s = h.session(on_event=broken)
    await s.handle(setup_msg())
    await s.handle(prompt("one"))
    await s.wait_idle()
    assert [m["token"] for m in h.sent] == ["Reply one."]



@dataclass
class Told:
    say: str | None
    handoff: dict | None = None
    said_it: bool = True
    told: bool = True


async def test_the_session_counts_her_replies_after_she_told_him():
    h = Harness(turns=[Told("Yes. It was for you."), Told("Go."), Told("I heard you.")])
    s = h.session()
    await s.handle(setup_msg("passenger"))
    for line in ("Was it me?", "What did your hand mean?", "I'm sorry."):
        await s.handle(prompt(line))
        await s.wait_idle()
    assert [c.get("since_told") for c, _ in h.calls] == [None, "0", "1"]
    assert h.calls[1][0].get("told") == "1"
