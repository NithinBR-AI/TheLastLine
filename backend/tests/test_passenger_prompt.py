"""Guards on app/characters/prompts/passenger.md, which the benchmark and the app both read."""
from __future__ import annotations

import re

import pytest

REQUIRED_SECTIONS = [
    "## Who you are",
    "## What you know",
    "## What you tell him",
    "## Facts you may state",
    "## CONTEXT from the application",
    "## How you speak",
    "## How you respond",
    "## What you must never do",
    "## Ending",
]


def test_prompt_markers_appear_once_each(prompt_file_text):
    assert prompt_file_text.count("<!-- PROMPT START -->") == 1
    assert prompt_file_text.count("<!-- PROMPT END -->") == 1


def test_prompt_has_exactly_one_context_placeholder(prompt_text):
    assert prompt_text.count("{{context}}") == 1


def test_prompt_has_no_other_placeholders(prompt_text):
    assert set(re.findall(r"\{\{(\w+)\}\}", prompt_text)) == {"context"}


@pytest.mark.parametrize("heading", REQUIRED_SECTIONS)
def test_prompt_has_required_section(prompt_text, heading):
    assert heading in prompt_text


def test_prompt_has_no_quoted_sample_sentences(prompt_text):
    """v4 lesson: models copy quoted example sentences word for word."""
    assert re.findall(r'"[^"\n]{15,}"', prompt_text) == []


def test_prompt_has_no_stage_direction_examples(prompt_text):
    assert "*pause*" not in prompt_text and "(quietly)" not in prompt_text


def test_prompt_states_the_knowledge_boundaries(prompt_text):
    t = prompt_text.lower()
    assert "never claim to have overheard" in t
    assert "never forgive on request" in t
    assert "never deliver a fixed ending" in t
    assert "never reveal that you are an ai" in t
    from app.engine import guards
    for note in (guards.BEFORE_NOTE, guards.ASK_NOTE, guards.LAST_HINT_NOTE):  # staged, not in the prompt
        assert "do not say or imply that the caller boarded" in note.lower()


def test_prompt_keeps_other_calls_out_of_context(prompt_text):
    """Option 1 (owner decision): she is told only what the operator says."""
    t = prompt_text.lower()
    assert "what the telephone operator told you" in t
    assert "anything the conductor or stationmaster said to the caller" in t
    # The v5 wording that made models treat a record as her memory must not return.
    assert "factual record kept by the telephone exchange" not in t


def test_prompt_is_short_enough_for_voice_latency(prompt_text):
    # v8 is about 7,000 characters. A large jump slows every turn of every call.
    assert len(prompt_text) < 9000


def test_prompt_is_ascii_or_common_punctuation_only(prompt_text):
    odd = {c for c in prompt_text if ord(c) > 127 and c not in "\u2019\u2018\u201c\u201d\u2014\u2013"}
    assert odd == set(), f"unexpected characters: {odd}"


def test_current_version_matches_last_changelog_row(prompt_file_text):
    current = re.search(r"^## (v\d+) \(current\)", prompt_file_text, re.MULTILINE)
    assert current, "no '(current)' version heading"
    rows = re.findall(r"^\| (v\d+) \|", prompt_file_text, re.MULTILINE)
    assert rows, "no changelog rows"
    assert rows[-1] == current.group(1)


def test_changelog_versions_are_contiguous_and_ascending(prompt_file_text):
    rows = [int(v[1:]) for v in re.findall(r"^\| (v\d+) \|", prompt_file_text, re.MULTILINE)]
    assert rows == list(range(1, len(rows) + 1))
