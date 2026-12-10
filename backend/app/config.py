"""Settings read from the environment.

Read on every call rather than cached, so tests can change the environment and
a redeploy with new variables needs no code change. All names are listed in
backend/.env.example (enforced by tests/test_repo_hygiene.py).
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _flag(value: str | None) -> bool:
    return (value or "").strip().lower() == "true"


@dataclass(frozen=True)
class Settings:
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_api_key_sid: str
    twilio_api_key_secret: str
    twilio_twiml_app_sid: str
    call_access_code: str
    allow_unsigned_local: bool
    max_session_seconds: int
    tts_provider: str
    tts_language: str
    voice_elias: str
    voice_conductor: str
    voice_stationmaster: str
    voice_passenger: str
    llm_model: str
    log_transcripts: bool = False

    @property
    def browser_calling_configured(self) -> bool:
        return all((
            self.twilio_account_sid,
            self.twilio_api_key_sid,
            self.twilio_api_key_secret,
            self.twilio_twiml_app_sid,
            self.call_access_code,
        ))


def on_vercel() -> bool:
    """Vercel sets VERCEL=1 in every deployment."""
    return os.environ.get("VERCEL", "").strip() == "1"


def get_settings() -> Settings:
    return Settings(
        twilio_account_sid=os.environ.get("TWILIO_ACCOUNT_SID", "").strip(),
        twilio_auth_token=os.environ.get("TWILIO_AUTH_TOKEN", "").strip(),
        twilio_api_key_sid=os.environ.get("TWILIO_API_KEY_SID", "").strip(),
        twilio_api_key_secret=os.environ.get("TWILIO_API_KEY_SECRET", "").strip(),
        twilio_twiml_app_sid=os.environ.get("TWILIO_TWIML_APP_SID", "").strip(),
        call_access_code=os.environ.get("CALL_ACCESS_CODE", "").strip(),
        # Never honoured on a deployed host, even if set there by mistake.
        allow_unsigned_local=_flag(os.environ.get("ALLOW_UNSIGNED_LOCAL")) and not on_vercel(),
        # S0: Vercel Hobby drops a socket at about 4.5 minutes. Stay well under it.
        max_session_seconds=int(os.environ.get("MAX_SESSION_SECONDS", "210")),
        tts_provider=os.environ.get("TTS_PROVIDER", "ElevenLabs").strip(),
        # Speech output only; speech recognition keeps Conversation Relay's default (en-US).
        # Without it, ElevenLabs v4 speaks British voices with an American accent (first live call).
        tts_language=os.environ.get("TTS_LANGUAGE", "en-GB").strip(),
        voice_elias=os.environ.get("VOICE_ELIAS", "").strip(),
        voice_conductor=os.environ.get("VOICE_CONDUCTOR", "").strip(),
        voice_stationmaster=os.environ.get("VOICE_STATIONMASTER", "").strip(),
        voice_passenger=os.environ.get("VOICE_PASSENGER", "").strip(),
        llm_model=os.environ.get("LLM_MODEL", "mistral.mistral-large-3-675b-instruct").strip(),
        # Testing only: log what the caller says and every reply. Turn off before judges call.
        log_transcripts=_flag(os.environ.get("LOG_TRANSCRIPTS")),
    )
