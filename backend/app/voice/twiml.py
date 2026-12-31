"""TwiML documents returned to Twilio."""
from __future__ import annotations

from twilio.twiml.voice_response import VoiceResponse


def connect_relay(
    *,
    relay_url: str,
    action_url: str,
    greeting: str,
    tts_provider: str,
    tts_language: str = "",
    hints: str = "",
    transcription_provider: str = "",
    speech_model: str = "",
    voice: str,
    parameters: dict[str, str],
    play_url: str = "",
) -> str:
    """Start a Conversation Relay session for one character.

    `parameters` reach our WebSocket in the setup message (customParameters).
    `action_url` receives Twilio's request when the session ends, which is where
    the next character's session is started (transition option D).
    `play_url`, if given, is a short sound Twilio plays to the caller before the session starts.
    """
    response = VoiceResponse()
    if play_url:
        response.play(play_url)
    connect = response.connect(action=action_url)
    attrs = {
        "url": relay_url,
        "welcome_greeting": greeting,
        "tts_provider": tts_provider,
        # Reconnect after an unexpected drop; Vercel can cut a socket without warning (S0).
        "application_reconnect": "true",
    }
    if hints:
        attrs["hints"] = hints
    if transcription_provider:
        attrs["transcription_provider"] = transcription_provider
    if speech_model:
        attrs["speech_model"] = speech_model
    if tts_language:
        attrs["tts_language"] = tts_language
    if voice:
        attrs["voice"] = voice
    relay = connect.conversation_relay(**attrs)
    for name, value in parameters.items():
        relay.parameter(name=name, value=value)
    return str(response)


def hangup() -> str:
    response = VoiceResponse()
    response.hangup()
    return str(response)
