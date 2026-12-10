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
