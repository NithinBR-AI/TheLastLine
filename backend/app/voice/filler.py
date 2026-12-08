"""
Latency masking filler phrases.

While the LLM is generating a response, Conversation Relay can be sent a
short in-world utterance so the caller hears something instead of silence.
The filler is sent only if the first token from the LLM has not arrived
within FILLER_THRESHOLD_MS milliseconds.

Pattern sourced from Twilio's Blueprint for a Voice AI Agent with Guardrails.
Phrases are Elias's. Other characters get their own lists when their voices
are chosen.
"""
import random

FILLER_THRESHOLD_MS = 1000

FILLER_PHRASES = [
    "One moment.",
    "Hold the line.",
    "Let me see who's on the board.",
    "Mm. Give me a second.",
]


def get_filler() -> str:
    return random.choice(FILLER_PHRASES)
