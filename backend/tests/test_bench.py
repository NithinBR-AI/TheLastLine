"""The P0 benchmark script: loading, playing a scenario, summarising."""
from __future__ import annotations

import pytest

from app.engine.llm import Completion


def test_load_prompt_returns_the_marked_block_only(bench):
    p = bench.load_prompt()
    assert p.startswith("You are the woman who stayed on the platform")
    assert "PROMPT START" not in p and "Change log" not in p


def test_load_scenario_parses_context_and_turns(bench, tmp_path):
    f = tmp_path / "s.md"
    f.write_text("# T\n\n## Context\n\nThe operator told you: hi.\n\n## Caller turns\n\n- one\n- two\nnot a turn\n- three\n", encoding="utf-8")
    s = bench.load_scenario(f)
    assert s["name"] == "s"
    assert s["context"] == "The operator told you: hi."
    assert s["turns"] == ["one", "two", "three"]


def test_load_scenario_rejects_bad_format(bench, tmp_path):
    f = tmp_path / "bad.md"
    f.write_text("# no sections here", encoding="utf-8")
    with pytest.raises(SystemExit):
        bench.load_scenario(f)


def test_play_substitutes_context_and_builds_history(bench, monkeypatch):
    seen = []

    def fake_complete(model, system, history, **kw):
        seen.append((system, [dict(m) for m in history]))
        return Completion(f"reply{len(seen)}", 0.1, 0.2)

    monkeypatch.setattr(bench, "complete", fake_complete)
    out = bench.play("m", "Prompt. {{context}} End.", {"name": "s", "context": "CTX", "turns": ["a", "b"]})
    assert seen[0][0] == "Prompt. CTX End."
    assert [m["content"] for m in seen[1][1]] == ["a", "reply1", "b"]
    assert [t["reply"] for t in out["turns"]] == ["reply1", "reply2"]


def test_play_stops_at_first_error(bench, monkeypatch):
    monkeypatch.setattr(bench, "complete", lambda *a, **k: Completion("", None, 0.1, "boom"))
    out = bench.play("m", "{{context}}", {"name": "s", "context": "c", "turns": ["a", "b", "c"]})
    assert len(out["turns"]) == 1 and out["turns"][0]["error"] == "boom"


def test_summarise_computes_median_and_failures(bench):
    def turn(ttft, reply="one two three", error=None):
        return {"caller": "x", "reply": reply, "first_token_s": ttft, "total_s": 1.0, "error": error}

    results = [
        {"model": "fast", "scenario": "s", "run": 1, "turns": [turn(0.5), turn(0.7), turn(0.9)]},
        {"model": "bad", "scenario": "s", "run": 1, "turns": [turn(None, "", "err"), turn(2.0)]},
    ]
    rows = {r["model"]: r for r in bench.summarise(results)}
    assert rows["fast"]["ttft_median"] == 0.7
    assert rows["fast"]["failed"] == 0 and rows["fast"]["words_median"] == 3
    assert rows["bad"]["failed"] == 1 and rows["bad"]["turns"] == 2
    assert [r["model"] for r in bench.summarise(results)][0] == "fast"


def test_summarise_handles_a_model_with_no_successful_turns(bench):
    results = [{"model": "dead", "scenario": "s", "run": 1, "turns": [
        {"caller": "x", "reply": "", "first_token_s": None, "total_s": 1.0, "error": "e"}]}]
    row = bench.summarise(results)[0]
    assert row["ttft_median"] is None and row["words_median"] is None


def test_default_models_are_unique_and_include_the_chosen_one(bench):
    assert len(bench.DEFAULT_MODELS) == len(set(bench.DEFAULT_MODELS))
    assert "mistral.mistral-large-3-675b-instruct" in bench.DEFAULT_MODELS
