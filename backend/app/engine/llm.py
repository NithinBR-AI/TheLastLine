"""Single adapter for the LLM endpoint (AWS Bedrock Mantle, OpenAI-compatible).

Every model call in the project goes through this module, so the endpoint or
model can change in one place. Reads MANTLE_BASE_URL and MANTLE_API_KEY from
the environment. TLS verification stays on.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass

from openai import OpenAI

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)
# Em or en dashes, or a hyphen standing alone between spaces, with any run of them. Not "22-47" or "well-lit".
_DASH = r"(?:[\u2014\u2013]|(?<!\S)-(?!\S))"
_DASH_RUN = re.compile(r"\s*" + _DASH + r"(?:\s|" + _DASH + r")*")

_client: OpenAI | None = None


@dataclass(frozen=True)
class Completion:
    """Result of one streamed completion."""

    text: str
    first_token_s: float | None  # seconds from request to first non-empty content
    total_s: float
    error: str | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.environ["MANTLE_BASE_URL"],
            api_key=os.environ["MANTLE_API_KEY"],
            default_headers={"openai-project": "default"},
            # Per request (and per read while streaming), so a hung call fails fast enough for
            # the one retry to fit inside the relay's whole-turn deadline (TURN_DEADLINE_S, 8 s).
            timeout=5.0,
            max_retries=0,  # the SDK's own retries would multiply the timeout; turns.py retries instead
        )
    return _client


def clean(text: str) -> str:
    """Remove reasoning blocks and surrounding whitespace from model output."""
    return _THINK_BLOCK.sub("", text).strip()


def speakable(text: str) -> str:
    """Make model text safe to read aloud: drop asterisks and collapse line breaks.

    P0 showed occasional `*emphasis*` and stray line breaks, which a speech
    engine would read out or pause on.
    """
    # Dashes: speech engines read them oddly or skip the pause; a comma is spoken cleanly.
    text = _DASH_RUN.sub(", ", text.replace("*", ""))
    return " ".join(text.split())


def complete(
    model: str,
    system: str,
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.8,
    max_tokens: int = 300,
    json_mode: bool = False,
) -> Completion:
    """Stream one chat completion and time it. Never raises; failures set `error`.

    json_mode asks the endpoint for a single JSON object. Checked on Mantle with
    mistral-large-3: 4 of 4 valid with it, 0 of 4 without it.
    """
    start = time.perf_counter()
    first: float | None = None
    parts: list[str] = []
    finish: str | None = None
    try:
        extra = {"response_format": {"type": "json_object"}} if json_mode else {}
        stream = _get_client().chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            messages=[{"role": "system", "content": system}, *messages],
            **extra,
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            finish = chunk.choices[0].finish_reason or finish
            piece = chunk.choices[0].delta.content
            if piece:
                if first is None and piece.strip():
                    first = time.perf_counter() - start
                parts.append(piece)
    except Exception as exc:  # noqa: BLE001 - adapter boundary, report as data
        return Completion("", first, time.perf_counter() - start, f"{type(exc).__name__}: {str(exc)[:160]}")
    elapsed = time.perf_counter() - start
    text = clean("".join(parts))
    if finish is None:
        # Seen in P0: the stream ended early with a partial word ("You", "I").
        return Completion(text, first, elapsed, "stream ended without a finish reason")
    return Completion(text, first, elapsed)
