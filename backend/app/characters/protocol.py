"""How each character's reply must be shaped, so the app can act on it.

Kept out of the prompt files so the characters' prompts stay about the character.
Every reply is one JSON object (the model is called in JSON mode):
- Elias:     {"say": "...", "connect": null | "conductor" | "stationmaster" | "passenger", "end_call": false}
- Witnesses: {"say": "...", "hang_up": false}
- Her:       {"say": "...", "hang_up": false, "he_said_it": false}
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


# Her extra field is her own reading of his last line. Speech recognition garbles the guess
# ("Was it me?" arrived as "Oh, with me?"), and only someone who heard the conversation can tell.
PASSENGER_FORMAT = """## Reply format
Reply with one JSON object and nothing else:
{"say": "<what you say aloud>", "hang_up": false, "he_said_it": false}
- say: your spoken words, following the speaking rules above.
- hang_up: true only when you are ending this conversation now, after saying goodbye.
- he_said_it: your own judgement of his last line only. True if in it he says, asks or guesses that he was the man who left you there, even half-finished or garbled by a bad line, for example asking whether it was him. Mentioning himself is not enough: asking whether you know him, whether you can hear him, or to be told is false. False otherwise. Judge it fresh every turn: the sections above only say what the application has recognised so far, not what he just said."""


def format_for(key: str) -> str:
    if key == "elias":
        return OPERATOR_FORMAT
    return PASSENGER_FORMAT if key == "passenger" else WITNESS_FORMAT
