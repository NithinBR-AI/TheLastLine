"""Calling routes: token, TwiML webhooks and handoffs, Conversation Relay WebSocket, call page."""
from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from twilio.request_validator import RequestValidator

from app.api import inbound
from app.characters import registry
from app.config import get_settings
from app.engine import story
from app.engine.llm import Completion
from app.main import app
from app.security.twilio_validation import is_valid_signature

AUTH = "test-auth-token-0123456789abcdef"
BASE = "http://testserver"

CONFIGURED = {
    "TWILIO_ACCOUNT_SID": "AC" + "a" * 32,
    "TWILIO_AUTH_TOKEN": AUTH,
    "TWILIO_API_KEY_SID": "SK" + "b" * 32,
    "TWILIO_API_KEY_SECRET": "s" * 32,
    "TWILIO_TWIML_APP_SID": "AP" + "c" * 32,
    "CALL_ACCESS_CODE": "open-sesame",
}
OTHER_ENV = ["ALLOW_UNSIGNED_LOCAL", "MAX_SESSION_SECONDS", "TTS_PROVIDER", "TTS_LANGUAGE", "LOG_TRANSCRIPTS", "VERCEL",
             "VOICE_ELIAS", "VOICE_CONDUCTOR", "VOICE_STATIONMASTER", "VOICE_PASSENGER"]


@pytest.fixture()
def env(monkeypatch):
    for k in list(CONFIGURED) + OTHER_ENV:
        monkeypatch.delenv(k, raising=False)

    def apply(**overrides):
        for k, v in {**CONFIGURED, **overrides}.items():
            if v is None:
                monkeypatch.delenv(k, raising=False)
            else:
                monkeypatch.setenv(k, v)

    return apply


@pytest.fixture()
def client():
    return TestClient(app)


def sign(url: str, params: dict | None = None) -> str:
    return RequestValidator(AUTH).compute_signature(url, params or {})


def relay_of(xml_text: str) -> ET.Element:
    return ET.fromstring(xml_text).find("Connect/ConversationRelay")


def params_of(relay: ET.Element) -> dict:
    return {p.get("name"): p.get("value") for p in relay.findall("Parameter")}


# --- signature helper and settings -----------------------------------------

def test_signature_valid_only_with_token_signature_and_matching_url():
    url = "https://example.test/twiml"
    good = RequestValidator(AUTH).compute_signature(url, {"A": "1"})
    assert is_valid_signature(AUTH, url, {"A": "1"}, good)
    assert not is_valid_signature(AUTH, url, {"A": "2"}, good)
    assert not is_valid_signature(AUTH, "https://example.test/other", {"A": "1"}, good)
    assert not is_valid_signature("", url, {"A": "1"}, good)
    assert not is_valid_signature(AUTH, url, {"A": "1"}, None)
    assert not is_valid_signature(AUTH, url, {"A": "1"}, "")


def test_settings_defaults(env):
    s = get_settings()
    assert s.max_session_seconds == 210
    assert s.tts_provider == "ElevenLabs"
    assert s.allow_unsigned_local is False
    assert s.browser_calling_configured is False


def test_settings_configured(env):
    env()
    assert get_settings().browser_calling_configured is True


def test_unsigned_local_flag_is_ignored_on_vercel(env, monkeypatch):
    env(ALLOW_UNSIGNED_LOCAL="true")
    assert get_settings().allow_unsigned_local is True
    monkeypatch.setenv("VERCEL", "1")
    assert get_settings().allow_unsigned_local is False


# --- /token ----------------------------------------------------------------

def test_token_unavailable_until_configured(env, client):
    env(CALL_ACCESS_CODE=None)
    assert client.post("/token", json={"code": "x"}).status_code == 503


def test_token_rejects_wrong_code(env, client):
    env()
    assert client.post("/token", json={"code": "wrong"}).status_code == 401


@pytest.mark.parametrize("body", [{}, {"code": ""}, {"code": "x" * 200}])
def test_token_validates_input(env, client, body):
    env()
    assert client.post("/token", json=body).status_code == 422


def test_token_grants_outgoing_calls_to_the_twiml_app_only(env, client):
    env()
    r = client.post("/token", json={"code": "open-sesame"})
    assert r.status_code == 200
    body = r.json()
    claims = pyjwt.decode(body["token"], options={"verify_signature": False})
    assert claims["iss"] == CONFIGURED["TWILIO_API_KEY_SID"]
    assert claims["sub"] == CONFIGURED["TWILIO_ACCOUNT_SID"]
    assert body["ttl"] == 600
    assert abs((claims["exp"] - time.time()) - 600) < 30
    voice = claims["grants"]["voice"]
    assert voice["outgoing"]["application_sid"] == CONFIGURED["TWILIO_TWIML_APP_SID"]
    assert "incoming" not in voice or voice["incoming"].get("allow") is False
    assert claims["grants"]["identity"].startswith("caller-")


def test_token_identities_are_unique(env, client):
    env()
    ids = {
        pyjwt.decode(client.post("/token", json={"code": "open-sesame"}).json()["token"],
                     options={"verify_signature": False})["grants"]["identity"]
        for _ in range(5)
    }
    assert len(ids) == 5


# --- /twiml: the call starts with Elias ------------------------------------

FORM = {"CallSid": "CA" + "1" * 32, "From": "client:caller-abc", "To": ""}


def test_twiml_rejects_unsigned_requests(env, client):
    env()
    assert client.post("/twiml", data=FORM).status_code == 403
    assert client.post("/twiml", data=FORM, headers={"X-Twilio-Signature": "bad"}).status_code == 403


def test_twiml_starts_elias_with_a_fresh_call_state(env, client):
    env(VOICE_ELIAS="Elias-Voice")
    r = client.post("/twiml", data=FORM, headers={"X-Twilio-Signature": sign(f"{BASE}/twiml", FORM)})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    connect = ET.fromstring(r.text).find("Connect")
    assert connect.get("action") == f"{BASE}/twiml/after"
    relay = connect.find("ConversationRelay")
    assert relay.get("url") == "ws://testserver/relay"
    assert relay.get("welcomeGreeting") == registry.get("elias").greeting
    assert relay.get("ttsProvider") == "ElevenLabs"
    assert relay.get("voice") == "Elias-Voice"
    assert relay.get("applicationReconnect") == "true"
    p = params_of(relay)
    assert p["character"] == "elias"
    assert story.CallState.from_param(p["state"]) == story.CallState()


def test_twiml_uses_wss_behind_https(env):
    env()
    https_client = TestClient(app, base_url="https://the-last-line.example")
    url = "https://the-last-line.example/twiml"
    r = https_client.post("/twiml", data=FORM, headers={"X-Twilio-Signature": sign(url, FORM)})
    assert relay_of(r.text).get("url") == "wss://the-last-line.example/relay"


def test_twiml_omits_voice_when_not_chosen(env, client):
    env()
    r = client.post("/twiml", data=FORM, headers={"X-Twilio-Signature": sign(f"{BASE}/twiml", FORM)})
    assert relay_of(r.text).get("voice") is None


def test_unsigned_allowed_only_with_local_flag(env, client):
    env(ALLOW_UNSIGNED_LOCAL="true")
    assert client.post("/twiml", data=FORM).status_code == 200


# --- /twiml/after: the next session, or hang up ------------------------------

def after(client, handoff: dict | None):
    form = {**FORM, "SessionStatus": "ended"}
    if handoff is not None:
        form["HandoffData"] = json.dumps(handoff)
    return client.post("/twiml/after", data=form, headers={"X-Twilio-Signature": sign(f"{BASE}/twiml/after", form)})


def test_after_session_requires_signature(env, client):
    env()
    assert client.post("/twiml/after", data=FORM).status_code == 403


def test_after_a_connection_the_next_character_answers_with_their_voice(env, client):
    env(VOICE_CONDUCTOR="Conductor-Voice")
    state = story.connect(story.CallState(), "conductor", "the person who was supposed to be on the train")
    r = after(client, story.handoff("conductor", state, "connect"))
    relay = relay_of(r.text)
    assert relay.get("welcomeGreeting") == "Conductor speaking."
    assert relay.get("voice") == "Conductor-Voice"
    p = params_of(relay)
    assert p["character"] == "conductor"
    assert story.CallState.from_param(p["state"]).lines_used == 1


def test_after_a_hang_up_elias_welcomes_the_caller_back(env, client):
    env()
    state = story.returned(story.connect(story.CallState(), "conductor", "x"), "conductor")
    relay = relay_of(after(client, story.handoff("elias", state, "hang_up")).text)
    assert relay.get("welcomeGreeting") == "That line's gone dark. Forty years I've put people through. Never once heard how it ended. You have two lines left."
    assert params_of(relay)["character"] == "elias"


@pytest.mark.parametrize("handoff", [None, {"next": None, "reason": "caller_done"}, {"next": "intruder"}])
def test_after_session_hangs_up_when_there_is_no_next_session(env, client, handoff):
    env()
    r = after(client, handoff)
    assert r.status_code == 200 and ET.fromstring(r.text).find("Hangup") is not None


# --- /relay ----------------------------------------------------------------

@pytest.fixture()
def fake_model(monkeypatch):
    calls = []
    replies = []

    def fake_complete(model, system, history, **kw):
        calls.append({"model": model, "system": system, "history": history, **kw})
        text = replies.pop(0) if replies else json.dumps({"say": "Who are you trying to reach?", "connect": None})
        return Completion(text, 0.1, 0.2)

    monkeypatch.setattr(inbound, "complete", fake_complete)
    return calls, replies


def open_relay(client):
    return client.websocket_connect("/relay", headers={"X-Twilio-Signature": sign("ws://testserver/relay")})


REAL_SID = "CA" + "0123456789abcdef" * 2


def setup(character="elias", state=None, call_sid="CA1", caller="client:caller-0123456789ab"):
    return json.dumps({"type": "setup", "callSid": call_sid, "from": caller,
                       "customParameters": {"character": character, "state": (state or story.CallState()).to_param()}})


def say(text):
    return json.dumps({"type": "prompt", "voicePrompt": text, "lang": "en-US", "last": True})


def test_speech_is_british_and_recognition_keeps_its_default(env, client):
    # First live call: British ElevenLabs voices came out American, because the language defaulted to en-US.
    env()
    relay = relay_of(client.post("/twiml", data={"CallSid": "CA1"},
                                 headers={"X-Twilio-Signature": sign("http://testserver/twiml", {"CallSid": "CA1"})}).text)
    assert relay.get("ttsLanguage") == "en-GB"
    assert "language" not in relay and "transcriptionLanguage" not in relay


def test_speech_recognition_gets_hints_for_the_words_callers_say(env, client):
    env()
    relay = relay_of(client.post("/twiml", data={"CallSid": "CA1"},
                                 headers={"X-Twilio-Signature": sign("http://testserver/twiml", {"CallSid": "CA1"})}).text)
    # Pinned, so a change in the account default cannot change what is heard.
    assert relay.get("transcriptionProvider") == "Deepgram" and relay.get("speechModel") == "nova-3-general"
    hints = [h.strip() for h in relay.get("hints").split(",")]
    for phrase in ("Was it me", "Am I the man", "the woman who stayed", "conductor", "stationmaster", "platform", "train",
                   "word", "the word", "that night", "what happened", "window"):
        assert phrase in hints
    assert not any("bye" in h.lower() for h in hints), "a goodbye heard by mistake ends the conversation"


def test_speech_language_can_be_changed(env, client):
    env(TTS_LANGUAGE="en-US")
    relay = relay_of(client.post("/twiml", data={"CallSid": "CA1"},
                                 headers={"X-Twilio-Signature": sign("http://testserver/twiml", {"CallSid": "CA1"})}).text)
    assert relay.get("ttsLanguage") == "en-US"


def _transcript_lines(monkeypatch):
    lines = []
    monkeypatch.setattr(inbound.logger, "info", lambda msg, *a: lines.append(msg % a) if msg.startswith("transcript") else None)
    return lines


def test_transcripts_are_not_logged_by_default(env, client, fake_model, monkeypatch):
    env()
    lines = _transcript_lines(monkeypatch)
    with open_relay(client) as ws:
        ws.send_text(setup())
        ws.send_text(say("My secret words."))
        ws.receive_text()
    assert lines == []


def test_transcripts_are_logged_when_turned_on(env, client, fake_model, monkeypatch):
    env(LOG_TRANSCRIPTS="true")
    lines = _transcript_lines(monkeypatch)
    with open_relay(client) as ws:
        ws.send_text(setup())
        ws.send_text(say("Someone, please."))
        ws.receive_text()
    assert lines == ["transcript call=CA1 character=elias caller='Someone, please.' "
                     "reply='Who are you trying to reach?' handoff=None"]


def test_each_session_start_moves_the_switchboard(env, client, fake_model, switchboard_sends):
    env()
    state = story.connect(story.connect(story.CallState(), "conductor", "x"), "stationmaster", "y")
    with open_relay(client) as ws:
        ws.send_text(setup("stationmaster", state, REAL_SID))
        ws.send_text(say("Hello?"))
        ws.receive_text()  # by the time he answers, the update has gone
    boards = [(sid, c) for sid, c in switchboard_sends if '"type":"switchboard"' in c]
    assert boards == [(REAL_SID, '{"type":"switchboard","character":"stationmaster","linesUsed":2}')]


def test_the_wiring_panel_hears_each_session_with_its_voice(env, client, fake_model, switchboard_sends):
    env(VOICE_CONDUCTOR="JBFqnCBsd6RMkjVDRZzb")
    with open_relay(client) as ws:
        ws.send_text(setup("conductor", story.connect(story.CallState(), "conductor", "x"), REAL_SID))
        ws.send_text(say("Hello?"))
        ws.receive_text()
    wires = [json.loads(c) for _, c in switchboard_sends if '"type":"wire"' in c]
    assert wires[0] == {"type": "wire", "event": "session", "character": "conductor",
                        "voice": "JBFqnCBsd6RMkjVDRZzb", "provider": "ElevenLabs", "language": "en-GB"}
    assert wires[1]["event"] == "reply" and wires[1]["character"] == "conductor"
    assert not any("Hello" in c or "reach" in c for _, c in switchboard_sends)  # nothing anyone said


def test_a_phone_call_gets_no_page_updates(env, client, fake_model, switchboard_sends):
    # A phone call has no page: sending would only fail and log a warning on every event.
    env()
    with open_relay(client) as ws:
        ws.send_text(setup("conductor", story.connect(story.CallState(), "conductor", "x"), REAL_SID, "+15555550100"))
        ws.send_text(say("Hello?"))
        assert json.loads(ws.receive_text())["type"] == "text"
    assert switchboard_sends == []


def test_no_switchboard_update_without_a_twilio_api_key(env, client, fake_model, switchboard_sends):
    env(TWILIO_API_KEY_SID=None)
    with open_relay(client) as ws:
        ws.send_text(setup(call_sid=REAL_SID))
        ws.send_text(say("Hello?"))
        ws.receive_text()
    assert switchboard_sends == []


def test_a_failing_switchboard_update_never_breaks_the_call(env, client, fake_model, monkeypatch):
    env()

    def failing_sender(*keys):
        def send(call_sid, content):
            raise RuntimeError("Twilio is down")
        return send

    monkeypatch.setattr("app.voice.call_messages.twilio_sender", failing_sender)
    with open_relay(client) as ws:
        ws.send_text(setup(call_sid=REAL_SID))
        ws.send_text(say("Hello?"))
        reply = json.loads(ws.receive_text())
    assert reply["token"] == "Who are you trying to reach?"


def test_the_call_page_moves_the_board_on_switchboard_messages():
    js = (inbound.STATIC / "call.js").read_text(encoding="utf-8")
    assert 'activeCall.on("messageReceived"' in js
    assert 'data.type !== "switchboard"' in js  # anything else is ignored
    assert "hasOwnProperty.call(JACK, data.character)" in js  # only known jacks


def test_relay_rejects_unsigned_handshake(env, client):
    env()
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/relay") as ws:
            ws.receive_text()
    assert exc.value.code == 1008


def test_unsigned_relay_stays_closed_on_vercel(env, client, monkeypatch):
    env(ALLOW_UNSIGNED_LOCAL="true")
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/relay") as ws:
            ws.receive_text()
    assert exc.value.code == 1008


def test_relay_answers_through_elias_in_json_mode(env, client, fake_model):
    env()
    calls, _ = fake_model
    with open_relay(client) as ws:
        ws.send_text(setup())
        ws.send_text(say("Hello?"))
        reply = json.loads(ws.receive_text())
    assert reply == {"type": "text", "token": "Who are you trying to reach?", "last": True}
    assert calls[0]["json_mode"] is True
    assert "You are Elias" in calls[0]["system"] and "Lines left: 3 of 3." in calls[0]["system"]
    assert calls[0]["history"][0]["content"] == registry.get("elias").greeting


def test_relay_connect_ends_the_session_with_a_handoff(env, client, fake_model, monkeypatch):
    env()
    _, replies = fake_model
    replies.append(json.dumps({"say": "First line to the conductor.", "connect": "conductor"}))
    monkeypatch.setattr("app.voice.conversation_relay.speech_seconds", lambda text: 0)
    with open_relay(client) as ws:
        ws.send_text(setup())
        ws.send_text(say("The person who was supposed to be on the train."))
        line = json.loads(ws.receive_text())
        end = json.loads(ws.receive_text())
    assert line["token"] == "First line to the conductor." and line["interruptible"] is False
    handoff = json.loads(end["handoffData"])
    assert handoff["next"] == "conductor"
    nxt = story.next_session(end["handoffData"])
    assert nxt.character == "conductor" and nxt.state.lines_used == 1


def test_relay_speaks_the_fallback_line_when_the_model_fails(env, client, monkeypatch):
    env()
    monkeypatch.setattr(inbound, "complete", lambda *a, **k: Completion("", None, 1.0, "stream ended without a finish reason"))
    with open_relay(client) as ws:
        ws.send_text(setup())
        ws.send_text(say("Hello?"))
        assert json.loads(ws.receive_text())["token"] == registry.FALLBACK_LINE


def test_relay_ignores_bad_json(env, client, fake_model):
    env()
    with open_relay(client) as ws:
        ws.send_text("not json")
        ws.send_text(setup())
        ws.send_text(say("Hi"))
        assert json.loads(ws.receive_text())["type"] == "text"


def test_relay_time_limit_hands_a_witness_back_to_elias(env, client, fake_model, monkeypatch):
    env(MAX_SESSION_SECONDS="0")
    monkeypatch.setattr("app.voice.conversation_relay.speech_seconds", lambda text: 0)
    state = story.connect(story.CallState(), "stationmaster", "x")
    with open_relay(client) as ws:
        ws.send_text(setup("stationmaster", state))
        first = json.loads(ws.receive_text())
        second = json.loads(ws.receive_text())
    assert first["token"] == registry.CLOSING_LINE and first["interruptible"] is False
    assert story.next_session(second["handoffData"]).character == "elias"


# --- call page --------------------------------------------------------------

def test_the_bare_address_goes_to_the_call_page(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/call"
    assert client.get("/").status_code == 200  # followed through to the page


def test_call_page_and_assets_are_served(client):
    page = client.get("/call")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    assert client.get("/static/call.js").status_code == 200
    assert client.get("/static/call.css").status_code == 200


def test_call_page_tells_a_first_time_caller_what_to_do(client):
    page = client.get("/call").text
    how = page.index("How to play")
    assert how < page.index('id="call-form"')  # read before the code field and the button
    for words in ("spoken call", "Someone who worked on the train that night.", "say <strong>goodbye</strong>",
                  "A full call takes about five minutes."):
        assert words in page
    assert ">End the call<" in page and ">Hang up<" not in page  # Hang up read as how to leave a character
    assert 'placeholder="from the Devpost testing instructions"' in page


def test_a_link_with_the_code_after_hash_fills_it_in_and_clears_it():
    js = (inbound.STATIC / "call.js").read_text(encoding="utf-8")
    assert "location.hash" in js and "history.replaceState" in js


def test_the_station_clock_is_the_storys_night_not_the_viewers():
    # It counted down to the viewer's own midnight ("03:08:25"), which contradicted Elias's "nearly midnight".
    js = (inbound.STATIC / "call.js").read_text(encoding="utf-8")
    assert "CLOCK_START_S = 23 * 3600 + 52 * 60" in js and "setHours(24" not in js


def test_the_wiring_switch_is_by_the_board_and_off_by_default(client):
    page = client.get("/call").text
    assert page.index('id="wiring-toggle"') < page.index('class="desk"')  # on the board, not the desk
    assert '<ol id="wire" class="wire" hidden' in page
    js = (inbound.STATIC / "call.js").read_text(encoding="utf-8")
    assert "textContent = part[1]" in js and "innerHTML" not in js  # nothing received is ever parsed as HTML


def test_call_page_never_names_her(client):
    """Story rule: the caller has to bring himself to ask. The board does not label her line."""
    html = client.get("/call").text.lower()
    assert "passenger" not in html
    assert 'data-person="unmarked"' in html


def test_call_script_maps_her_to_the_unmarked_jack(client):
    js = client.get("/static/call.js").text
    assert 'passenger: "unmarked"' in js and '"exchange:connection"' in js


def test_call_page_pins_the_sdk_with_an_integrity_hash(client):
    html = client.get("/call").text
    assert "@twilio/voice-sdk@2.19.1/dist/twilio.min.js" in html
    assert 'integrity="sha384-' in html and 'crossorigin="anonymous"' in html
    assert "Twilio Voice and Conversation Relay" in html, "rules: make Twilio usage clear"
