"""How each character's reply must be shaped, so the app can act on it.

Kept out of the prompt files so the characters' prompts stay about the character.
Every reply is one JSON object (the model is called in JSON mode):
- Elias:     {"say": "...", "connect": null | "conductor" | "stationmaster" | "passenger", "end_call": false}
- Witnesses: {"say": "...", "hang_up": false}
"""
from __future__ import annotations

OPERATOR_FORMAT = """## Reply format
Reply with one JSON object and nothing else:
{"say": "<what you say aloud>", "connect": null, "end_call": false}
- say: your spoken words, following the speaking rules above.
- connect: null, or exactly one of "conductor", "stationmaster", "passenger" when you are putting the call through now.
- end_call: true only when you are ending the whole call now.
- say and connect must agree: if your words put the call through, set connect; if connect is null, do not say you are connecting."""

WITNESS_FORMAT = """## Reply format
Reply with one JSON object and nothing else:
{"say": "<what you say aloud>", "hang_up": false}
- say: your spoken words, following the speaking rules above.
- hang_up: true only when you are ending this conversation now, after saying goodbye."""


def format_for(key: str) -> str:
    return OPERATOR_FORMAT if key == "elias" else WITNESS_FORMAT
