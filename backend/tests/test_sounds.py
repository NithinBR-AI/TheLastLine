"""Handoff sounds: a short sound before each session, served as plain static files Twilio can fetch."""
from __future__ import annotations

import wave
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from app.characters import registry
from app.engine import story
from app.main import app
from app.voice import twiml
from tests.conftest import BACKEND
from tests.test_inbound import AUTH, BASE, FORM, env  # noqa: F401  (env is a fixture)

SOUND_DIR = BACKEND / "app" / "static" / "sounds"
WAV_TYPES = {"audio/wav", "audio/wave", "audio/x-wav"}   # what Twilio's <Play> accepts for WAV
MAX_SECONDS = 2.5   # each handoff is this much longer; keep them short


@pytest.fixture()
def client():
    return TestClient(app)


def children(xml_text: str) -> list[str]:
    return [c.tag for c in ET.fromstring(xml_text)]


def after(client, handoff: dict):
    import json
    form = {**FORM, "SessionStatus": "ended", "HandoffData": json.dumps(handoff)}
    sig = RequestValidator(AUTH).compute_signature(f"{BASE}/twiml/after", form)
    return client.post("/twiml/after", data=form, headers={"X-Twilio-Signature": sig})


# --- TwiML: a <Play> before the <Connect> ------------------------------------

def test_play_comes_before_connect_when_there_is_a_sound():
    xml = twiml.connect_relay(relay_url="wss://x/relay", action_url="https://x/twiml/after", greeting="Hi.",
                              tts_provider="ElevenLabs", voice="", parameters={}, play_url="https://x/static/sounds/a.wav")
    assert children(xml) == ["Play", "Connect"]
    assert ET.fromstring(xml).find("Play").text == "https://x/static/sounds/a.wav"


def test_no_play_without_a_sound():
    xml = twiml.connect_relay(relay_url="wss://x/relay", action_url="https://x/twiml/after", greeting="Hi.",
                              tts_provider="ElevenLabs", voice="", parameters={})
    assert children(xml) == ["Connect"]


def test_the_call_opens_straight_into_elias_with_no_sound(env, client):
    env()
    sig = RequestValidator(AUTH).compute_signature(f"{BASE}/twiml", FORM)
    r = client.post("/twiml", data=FORM, headers={"X-Twilio-Signature": sig})
    assert children(r.text) == ["Connect"]


@pytest.mark.parametrize("who, sound", [("conductor", "conductor.wav"), ("stationmaster", "stationmaster.wav"),
                                        ("passenger", "her.wav")])
def test_each_person_you_are_put_through_to_has_their_own_sound(env, client, who, sound):
    env()
    state = story.connect(story.CallState(), who, "x")
    r = after(client, story.handoff(who, state, "connect"))
    assert children(r.text) == ["Play", "Connect"]
    assert ET.fromstring(r.text).find("Play").text == f"{BASE}/static/sounds/{sound}"


def test_coming_back_to_elias_is_a_switchboard_click(env, client):
    env()
    state = story.returned(story.connect(story.CallState(), "conductor", "x"), "conductor")
    r = after(client, story.handoff("elias", state, "hang_up"))
    assert ET.fromstring(r.text).find("Play").text == f"{BASE}/static/sounds/switchboard.wav"


def test_the_sound_url_is_https_behind_https(env):
    env()
    https_client = TestClient(app, base_url="https://the-last-line.example")
    state = story.connect(story.CallState(), "conductor", "x")
    import json
    form = {**FORM, "SessionStatus": "ended", "HandoffData": json.dumps(story.handoff("conductor", state, "connect"))}
    url = "https://the-last-line.example/twiml/after"
    r = https_client.post("/twiml/after", data=form, headers={"X-Twilio-Signature": RequestValidator(AUTH).compute_signature(url, form)})
    assert ET.fromstring(r.text).find("Play").text == "https://the-last-line.example/static/sounds/conductor.wav"


def test_hanging_up_plays_nothing(env, client):
    env()
    r = after(client, {"next": None, "reason": "caller_done"})
    assert children(r.text) == ["Hangup"]


# --- the files ----------------------------------------------------------------

def _used() -> set[str]:
    return set(registry.SOUNDS.values()) | {registry.RETURN_SOUND}


def test_every_sound_the_app_plays_exists_and_no_other_file_is_left_behind():
    assert {p.name for p in SOUND_DIR.glob("*.wav")} == _used()


@pytest.mark.parametrize("name", sorted(_used()))
def test_each_sound_is_a_short_mono_16_bit_wav(name):
    with wave.open(str(SOUND_DIR / name), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth()) == (1, 2)
        assert w.getframerate() in (8000, 16000, 22050, 44100)
        assert 0.5 <= w.getnframes() / w.getframerate() <= MAX_SECONDS


@pytest.mark.parametrize("name", sorted(_used()))
def test_each_sound_is_served_without_a_signature_as_a_type_twilio_plays(name, client):
    r = client.get(f"/static/sounds/{name}")
    assert r.status_code == 200
    assert r.headers["content-type"].split(";")[0] in WAV_TYPES
    assert len(r.content) > 10_000


def test_every_character_who_can_be_put_through_has_a_sound():
    assert set(registry.SOUNDS) == set(registry.WITNESSES)
