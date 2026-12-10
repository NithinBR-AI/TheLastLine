"""The four character prompts and the registry that loads them."""
from __future__ import annotations

import re

import pytest

from app.characters import protocol, registry

KEYS = ["elias", "conductor", "stationmaster", "passenger"]


def file_text(key):
    return (registry.PROMPT_DIR / f"{key}.md").read_text(encoding="utf-8")


def test_registry_has_exactly_the_four_characters():
    assert sorted(registry.CHARACTERS) == sorted(KEYS)
    assert registry.WITNESSES == ("conductor", "stationmaster", "passenger")


def test_every_prompt_file_exists_and_nothing_else():
    assert sorted(p.stem for p in registry.PROMPT_DIR.glob("*.md")) == sorted(KEYS)


@pytest.mark.parametrize("key", KEYS)
def test_prompt_has_markers_and_one_context_placeholder(key):
    text = file_text(key)
    assert text.count("<!-- PROMPT START -->") == 1 and text.count("<!-- PROMPT END -->") == 1
    assert registry.prompt_text(key).count("{{context}}") == 1
    assert set(re.findall(r"\{\{(\w+)\}\}", registry.prompt_text(key))) == {"context"}


@pytest.mark.parametrize("key", KEYS)
def test_prompt_has_no_quoted_sample_sentences(key):
    """Lesson from the Passenger tests: models copy quoted example lines word for word."""
    assert re.findall(r'"[^"\n]{15,}"', registry.prompt_text(key)) == []


@pytest.mark.parametrize("key", KEYS)
def test_prompt_keeps_the_shared_rules(key):
    p = registry.prompt_text(key).lower()
    assert "never say you are an ai" in p or "never reveal that you are an ai" in p
    assert "asterisks" in p


@pytest.mark.parametrize("key", KEYS)
def test_current_version_matches_the_last_changelog_row(key):
    text = file_text(key)
    current = re.search(r"^## (v\d+) \(current\)", text, re.MULTILINE)
    rows = re.findall(r"^\| (v\d+) \|", text, re.MULTILINE)
    assert current and rows and rows[-1] == current.group(1)
    assert [int(v[1:]) for v in rows] == list(range(1, len(rows) + 1))


def test_system_prompt_fills_context_and_appends_the_right_format():
    elias = registry.system_prompt("elias", "Lines left: 3 of 3.")
    assert "Lines left: 3 of 3." in elias and elias.endswith(protocol.OPERATOR_FORMAT)
    witness = registry.system_prompt("conductor", "")
    assert "none" in witness and witness.endswith(protocol.WITNESS_FORMAT)


def test_elias_knows_the_board_but_not_what_happened():
    p = registry.prompt_text("elias").lower()
    for who in ("conductor", "stationmaster", "passenger"):
        assert f"- {who}:" in p
    assert "do not listen in" in p
    assert "never give her a title or a label" in p
    assert "never ask for names" in p


def test_stationmaster_keeps_the_reveal_until_asked():
    p = registry.prompt_text("stationmaster").lower()
    assert "absent, not missing" in p
    assert "## what you do not say first" in p and "do not volunteer this" in p
    assert "he got on the train" in p and "never answer that question with a bare yes or no" in p
    # Her word for him (premise v2): about "him", kept apart from the record, then "until tonight".
    assert "he was to be told she wasn't missing; she was where she chose to be" in p
    assert "the record and the message are two different things" in p
    assert "nobody has ever asked for her. until tonight" in p
    assert "do not guess who the caller is" in p


def test_nobody_but_her_prompt_speaks_for_her_feelings():
    for key in ("elias", "conductor", "stationmaster"):
        p = registry.prompt_text(key).lower()
        assert "forgive" not in p


def test_labels_and_greetings_are_short_plain_speech():
    for c in registry.CHARACTERS.values():
        # Elias's opening sets the scene and the three-line limit (owner-approved wording), so it may run longer.
        limit = 25 if c.is_operator else 12
        assert 0 < len(c.greeting.split()) <= limit and "*" not in c.greeting
        assert c.voice_setting.startswith("voice_")


def test_fallback_and_closing_lines_are_plain_speech():
    for line in (registry.FALLBACK_LINE, registry.CLOSING_LINE):
        assert line and "*" not in line and len(line.split()) <= 12



def test_each_witness_wants_one_thing_from_the_caller():
    c = registry.prompt_text("conductor").lower()
    s = registry.prompt_text("stationmaster").lower()
    assert "whether she got home all right" in c and "never ask it twice" in c
    assert "what made them ask for her now" in s and "never as an accusation" in s
    for p in (c, s):
        assert "never suggest the caller would know" in p or "add nothing" in p
