"""The LLM adapter: streaming, timing, error handling, text cleanup."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from hypothesis import given, strategies as st

from app.engine import llm
from app.engine.llm import clean, complete, speakable


# --- clean -----------------------------------------------------------------

def test_clean_removes_reasoning_block():
    assert clean("<think>plan</think>\nI was there.") == "I was there."


def test_clean_removes_multiline_reasoning_block():
    assert clean("<think>line one\nline two</think>Then don't.") == "Then don't."


def test_clean_strips_whitespace():
    assert clean("  hello \n") == "hello"


# --- speakable -------------------------------------------------------------

def test_speakable_strips_asterisks_and_line_breaks():
    assert speakable("Who is *they*?\n\nI was there.  ") == "Who is they? I was there."


def test_speakable_turns_dashes_into_commas():
    assert speakable("You always did that\u2014cut in.") == "You always did that, cut in."
    assert speakable("Wait \u2013 no - not yet.") == "Wait, no, not yet."
    assert speakable("The well-lit 22-47 platform.") == "The well-lit 22-47 platform."


def test_speakable_leaves_plain_text_alone():
    assert speakable("Then don't.") == "Then don't."


@given(st.text())
def test_speakable_output_has_no_asterisks_or_whitespace_runs(s):
    out = speakable(s)
    assert "*" not in out
    assert "\n" not in out and "\t" not in out
    assert "  " not in out
    assert out == out.strip()


@given(st.text())
def test_speakable_is_idempotent(s):
    assert speakable(speakable(s)) == speakable(s)


# --- complete: success path ------------------------------------------------

def test_complete_joins_chunks_and_reports_timing(fake_client):
    c = fake_client.chunk
    fake_client.chunks = [c(None), c("I "), c("was "), c("there.", finish="stop")]
    r = complete("m", "sys", [{"role": "user", "content": "hi"}])
    assert r.text == "I was there."
    assert r.error is None
    assert r.first_token_s is not None and r.first_token_s <= r.total_s


def test_complete_ignores_chunks_without_choices(fake_client):
    c = fake_client.chunk
    fake_client.chunks = [c("Yes.", finish="stop"), c(choices=False)]
    assert complete("m", "sys", []).text == "Yes."


def test_complete_first_token_ignores_whitespace_only_pieces(fake_client):
    c = fake_client.chunk
    fake_client.chunks = [c(" "), c("Hello", finish="stop")]
    r = complete("m", "sys", [])
    assert r.text == "Hello"
    assert r.first_token_s is not None


def test_complete_strips_reasoning_block_from_stream(fake_client):
    c = fake_client.chunk
    fake_client.chunks = [c("<think>hmm</think>"), c("No.", finish="stop")]
    assert complete("m", "sys", []).text == "No."


def test_complete_sends_system_prompt_first_and_streams(fake_client):
    c = fake_client.chunk
    fake_client.chunks = [c("ok", finish="stop")]
    complete("model-x", "SYSTEM", [{"role": "user", "content": "hi"}], temperature=0.3, max_tokens=50)
    call = fake_client.calls[0]
    assert call["model"] == "model-x"
    assert call["stream"] is True
    assert call["temperature"] == 0.3
    assert call["max_tokens"] == 50
    assert call["messages"][0] == {"role": "system", "content": "SYSTEM"}
    assert call["messages"][1] == {"role": "user", "content": "hi"}


# --- complete: failure paths (never raises) --------------------------------

def test_complete_reports_error_when_request_fails(fake_client):
    fake_client.raise_on_create = RuntimeError("boom")
    r = complete("m", "sys", [])
    assert r.text == ""
    assert r.error is not None and "RuntimeError" in r.error and "boom" in r.error


def test_complete_reports_error_when_stream_breaks_midway(fake_client):
    c = fake_client.chunk
    fake_client.chunks = [c("You")]
    fake_client.raise_mid_stream = ConnectionError("reset")
    r = complete("m", "sys", [])
    assert r.error is not None and "ConnectionError" in r.error
    assert r.first_token_s is not None


def test_complete_flags_stream_that_ends_without_finish_reason(fake_client):
    """P0 saw replies cut to one word ('You', 'I') with no error."""
    c = fake_client.chunk
    fake_client.chunks = [c("You")]
    r = complete("m", "sys", [])
    assert r.error == "stream ended without a finish reason"
    assert r.text == "You"


def test_complete_truncates_long_error_messages(fake_client):
    fake_client.raise_on_create = RuntimeError("x" * 1000)
    assert len(complete("m", "sys", []).error) < 220


# --- client construction ---------------------------------------------------

def test_client_uses_env_and_keeps_tls_verification(monkeypatch):
    captured = {}

    def fake_openai(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr(llm, "_client", None)
    monkeypatch.setattr(llm, "OpenAI", fake_openai)
    monkeypatch.setenv("MANTLE_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("MANTLE_API_KEY", "k")
    llm._get_client()
    assert captured["base_url"] == "https://example.test/v1"
    assert captured["api_key"] == "k"
    assert captured["max_retries"] == 0
    assert "http_client" not in captured, "do not pass a custom client that disables TLS verification"
    monkeypatch.setattr(llm, "_client", None)


def test_client_requires_credentials(monkeypatch):
    monkeypatch.setattr(llm, "_client", None)
    monkeypatch.delenv("MANTLE_API_KEY", raising=False)
    monkeypatch.setenv("MANTLE_BASE_URL", "https://example.test/v1")
    with pytest.raises(KeyError):
        llm._get_client()
    monkeypatch.setattr(llm, "_client", None)
