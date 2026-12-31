"""The four characters: their prompts, first words and voice setting.

Prompts live in app/characters/prompts/<key>.md between PROMPT START / PROMPT END
markers, so they deploy with the code and can be edited without touching Python.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.characters.protocol import format_for

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
_MARKED = re.compile(r"<!-- PROMPT START -->(.*?)<!-- PROMPT END -->", re.DOTALL)

OPERATOR = "elias"
WITNESSES = ("conductor", "stationmaster", "passenger")

# Handoff sounds (app/static/sounds, made by scripts/gen_sounds.py), played before a session starts.
# A person you are put through to has their own; coming back to Elias is a switchboard click.
# The call's first session, Elias answering, has none, so the call opens at once.
SOUNDS = {"conductor": "conductor.wav", "stationmaster": "stationmaster.wav", "passenger": "her.wav"}
RETURN_SOUND = "switchboard.wav"


@dataclass(frozen=True)
class Character:
    key: str
    label: str          # how the transcript and the board name them; the call page never names her
    greeting: str       # spoken by Conversation Relay as the session opens (welcomeGreeting)
    voice_setting: str  # Settings attribute holding this character's TTS voice

    @property
    def is_operator(self) -> bool:
        return self.key == OPERATOR


CHARACTERS: dict[str, Character] = {
    # The opening sets the scene, the stakes and the limit in one breath (owner-approved wording).
    "elias": Character(
        "elias", "Elias",
        "Central exchange. Last night on the board; they switch us to automatic at midnight. "
        "You've three outside lines. Who are you trying to reach?",
        "voice_elias",
    ),
    "conductor": Character("conductor", "Conductor", "Conductor speaking.", "voice_conductor"),
    "stationmaster": Character("stationmaster", "Stationmaster", "Stationmaster's office.", "voice_stationmaster"),
    "passenger": Character("passenger", "Passenger", "Hello?", "voice_passenger"),
}

# Words and phrases callers say that speech recognition gets wrong (Conversation Relay `hints`).
# Live calls: "Was it me?" arrived as "Oh, with me?", "worked" as "walked", "train" as "track", "woman" as "man".
SPEECH_HINTS = (
    "Was it me", "Was that me", "Am I the man", "It was me", "woman", "the woman who stayed",
    "conductor", "stationmaster", "operator", "platform", "platform two", "train", "northbound",
    "the man at the window", "lamp post", "marked absent", "worked on the train",
    # Live calls 2026-12-16 and 12-23: "word" as "work", "that night" as "with my", "window" garbled.
    # Not "goodbye": a goodbye heard by mistake ends the conversation.
    "word", "the word", "that night", "what happened", "window",
)

# Speech recognition, pinned rather than left to the account default (Twilio's docs: new Conversation Relay
# accounts get Deepgram nova-3-general, its strongest general English model). Speech output is ttsLanguage.
TRANSCRIPTION_PROVIDER = "Deepgram"
SPEECH_MODEL = "nova-3-general"

# Said by the app, not the model, so they are always available.
FALLBACK_LINE = "The line crackled. Say that again?"
CLOSING_LINE = "The line is fading. I'll have to let you go."


def get(key: str) -> Character:
    return CHARACTERS[key]


@lru_cache(maxsize=None)
def prompt_text(key: str) -> str:
    text = (PROMPT_DIR / f"{key}.md").read_text(encoding="utf-8")
    m = _MARKED.search(text)
    if not m:
        raise ValueError(f"prompt markers missing in prompts/{key}.md")
    return m.group(1).strip()


@lru_cache(maxsize=None)
def prompt_block(key: str, name: str) -> str:
    """A stage block from a prompt file, between <!-- NAME START --> and <!-- NAME END -->.
    The app adds one to her prompt for the stage she is in (engine/her.py)."""
    text = (PROMPT_DIR / f"{key}.md").read_text(encoding="utf-8")
    m = re.search(rf"<!-- {re.escape(name)} START -->(.*?)<!-- {re.escape(name)} END -->", text, re.DOTALL)
    if not m:
        raise ValueError(f"block {name} missing in prompts/{key}.md")
    return m.group(1).strip()


def system_prompt(key: str, context: str) -> str:
    """The character's prompt with CONTEXT filled in, followed by the reply format."""
    return prompt_text(key).replace("{{context}}", context.strip() or "none") + "\n\n" + format_for(key)
