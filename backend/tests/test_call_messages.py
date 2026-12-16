"""Switchboard updates: the server tells the caller's page who is on the line (Twilio Call Message Events)."""
from __future__ import annotations

import json

import pytest

from app.engine import story
from app.engine.story import CallState
from app.voice import call_messages

SID = "CA" + "0123456789abcdef" * 2


def custom(character: str, state: CallState) -> dict[str, str]:
    return {"character": character, "state": state.to_param()}


@pytest.mark.parametrize(("caller", "page"), [
    ("client:caller-0123456789ab", True),  # the Voice SDK in the browser
    ("+15555550100", False),               # a phone
    ("", False), (None, False), (123, False),
])
def test_only_a_browser_caller_has_a_page(caller, page):
    assert call_messages.has_page(caller) is page


@pytest.mark.parametrize(("path", "character", "used"), [
    ([], "elias", 0),
    (["conductor"], "conductor", 1),
    (["conductor", "stationmaster"], "stationmaster", 2),
    (["conductor", "stationmaster", "passenger"], "passenger", 3),
])
def test_content_says_who_is_on_the_line_and_how_many_lines_are_used(path, character, used):
    s = CallState()
    for to in path:
        s = story.connect(s, to, "x")
    assert json.loads(call_messages.switchboard_content(custom(character, s))) == {
        "type": "switchboard", "character": character, "linesUsed": used,
    }


def test_content_from_tampered_parameters_is_clamped():
    data = json.loads(call_messages.switchboard_content({"character": "nobody", "state": '{"used": 99}'}))
    assert data == {"type": "switchboard", "character": "elias", "linesUsed": 3}


def test_content_carries_nothing_the_caller_said():
    s = story.connect(CallState(), "conductor", "my secret words")
    assert "secret" not in call_messages.switchboard_content(custom("conductor", s))


async def test_a_real_call_gets_one_update():
    sent = []
    await call_messages.send_switchboard(SID, custom("elias", CallState()), lambda sid, c: sent.append((sid, c)))
    assert sent == [(SID, call_messages.switchboard_content(custom("elias", CallState())))]


@pytest.mark.parametrize("call_sid", [None, "", "CA123", "CA-practice-1a2b3c4d", "XX" + "0" * 32, SID.upper()])
async def test_no_update_without_a_real_twilio_call(call_sid):
    sent = []
    await call_messages.send_switchboard(call_sid, custom("elias", CallState()), lambda sid, c: sent.append(sid))
    assert sent == []


async def test_no_update_when_twilio_is_not_configured():
    await call_messages.send_switchboard(SID, custom("elias", CallState()), None)  # does nothing, raises nothing


async def test_a_failed_send_is_logged_and_never_raises(monkeypatch):
    logged = []
    monkeypatch.setattr(call_messages.logger, "warning", lambda msg, *args: logged.append(msg % args))

    def broken(sid, content):
        raise RuntimeError("Twilio said no, and here is a secret token")

    await call_messages.send_switchboard(SID, custom("elias", CallState()), broken)
    assert logged == [f"switchboard update failed call={SID}: RuntimeError"]  # only the error type, never the text


def test_the_twilio_library_does_not_flood_the_call_logs():
    import logging
    assert logging.getLogger("twilio.http_client").getEffectiveLevel() >= logging.WARNING


# --- the wiring panel ---------------------------------------------------------

def test_wire_events_carry_only_allowed_fields():
    data = json.loads(call_messages.wire_content({
        "event": "reply", "character": "passenger", "seconds": 0.9, "fallback": False, "late": False,
        "say": "I raised my hand, and it was for you.", "caller": "Was it me?", "said_it": True,
    }))
    assert data == {"type": "wire", "event": "reply", "character": "passenger", "seconds": 0.9, "fallback": False, "late": False}


@pytest.mark.parametrize("event", ["guess", "reversal", "said_it", "transcript", None])
def test_events_the_panel_does_not_show_are_never_sent(event):
    assert call_messages.wire_content({"event": event, "character": "passenger"}) is None


def test_wire_values_are_checked():
    data = json.loads(call_messages.wire_content({
        "event": "handoff", "character": "her", "next": "the man", "reason": "he guessed",
        "heard_chars": True, "uninterruptible": "yes", "voice": "x" * 99,
    }))
    assert data == {"type": "wire", "event": "handoff", "voice": "x" * 40}


async def test_a_wire_event_is_sent_like_a_switchboard_update():
    sent = []
    await call_messages.send_wire(SID, {"event": "interrupt", "character": "elias", "heard_chars": 12},
                                  lambda sid, c: sent.append((sid, c)))
    assert sent == [(SID, '{"type":"wire","event":"interrupt","character":"elias","heard_chars":12}')]


async def test_no_wire_event_for_the_practice_line():
    sent = []
    await call_messages.send_wire("CA-practice-1a2b3c4d", {"event": "session", "character": "elias"},
                                  lambda sid, c: sent.append(sid))
    assert sent == []
