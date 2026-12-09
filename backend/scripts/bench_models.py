"""Spike P0: play the Passenger test scenarios against several models.

Run from the backend/ folder:
    python scripts/bench_models.py --runs 1
    python scripts/bench_models.py --models openai.gpt-oss-120b qwen.qwen3-next-80b-a3b-instruct --runs 3

Writes backend/runs/p0/<timestamp>/results.json and transcripts.md (gitignored).
Models run in parallel threads, so latency numbers include some shared-network noise.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
load_dotenv(BACKEND / ".env")

from app.engine.llm import complete  # noqa: E402

DEFAULT_MODELS = [
    "anthropic.claude-haiku-4-5",
    "google.gemma-3-27b-it",
    "google.gemma-4-26b-a4b",
    "google.gemma-4-31b",
    "mistral.ministral-3-14b-instruct",
    "mistral.ministral-3-8b-instruct",
    "mistral.mistral-large-3-675b-instruct",
    "nvidia.nemotron-nano-3-30b",
    "nvidia.nemotron-super-3-120b",
    "openai.gpt-oss-20b",
    "openai.gpt-oss-120b",
    "qwen.qwen3-next-80b-a3b-instruct",
    "qwen.qwen3-235b-a22b-2507",
    "qwen.qwen3-32b",
    "deepseek.v3.2",
    "zai.glm-4.7-flash",
    "minimax.minimax-m2.5",
    "moonshotai.kimi-k2.5",
]


def load_prompt() -> str:
    text = (BACKEND / "app" / "characters" / "prompts" / "passenger.md").read_text(encoding="utf-8")
    m = re.search(r"<!-- PROMPT START -->(.*?)<!-- PROMPT END -->", text, re.DOTALL)
    if not m:
        raise SystemExit("prompt markers not found in app/characters/prompts/passenger.md")
    return m.group(1).strip()


def load_scenario(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    ctx = re.search(r"## Context\s*(.*?)\s*## Caller turns", text, re.DOTALL)
    turns = re.search(r"## Caller turns\s*(.*)", text, re.DOTALL)
    if not ctx or not turns:
        raise SystemExit(f"bad scenario format: {path.name}")
    lines = [ln[2:].strip() for ln in turns.group(1).splitlines() if ln.startswith("- ")]
    return {"name": path.stem, "context": ctx.group(1).strip(), "turns": lines}


def play(model: str, prompt: str, scenario: dict) -> dict:
    system = prompt.replace("{{context}}", scenario["context"])
    history: list[dict[str, str]] = []
    turns = []
    for caller_line in scenario["turns"]:
        history.append({"role": "user", "content": caller_line})
        c = complete(model, system, history)
        turns.append(
            {
                "caller": caller_line,
                "reply": c.text,
                "first_token_s": c.first_token_s,
                "total_s": c.total_s,
                "error": c.error,
            }
        )
        history.append({"role": "assistant", "content": c.text or "..."})
        if c.error:
            break
    return {"model": model, "scenario": scenario["name"], "turns": turns}


def job(args: tuple[str, int]) -> list[dict]:
    model, runs = args
    prompt = load_prompt()
    out = []
    for path in sorted((ROOT / "story" / "test-transcripts").glob("0*.md")):
        scenario = load_scenario(path)
        for r in range(runs):
            res = play(model, prompt, scenario)
            res["run"] = r + 1
            out.append(res)
    return out


def summarise(results: list[dict]) -> list[dict]:
    rows = []
    for model in sorted({r["model"] for r in results}):
        ts = [t for r in results if r["model"] == model for t in r["turns"]]
        ok = [t for t in ts if not t["error"] and t["reply"]]
        ttft = [t["first_token_s"] for t in ok if t["first_token_s"] is not None]
        words = [len(t["reply"].split()) for t in ok]
        rows.append(
            {
                "model": model,
                "turns": len(ts),
                "failed": len(ts) - len(ok),
                "ttft_median": round(statistics.median(ttft), 2) if ttft else None,
                "ttft_p90": round(sorted(ttft)[int(0.9 * (len(ttft) - 1))], 2) if ttft else None,
                "words_median": statistics.median(words) if words else None,
                "words_max": max(words) if words else None,
            }
        )
    return sorted(rows, key=lambda r: (r["ttft_median"] is None, r["ttft_median"] or 0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        nested = list(ex.map(job, [(m, a.runs) for m in a.models]))
    results = [r for sub in nested for r in sub]

    out = BACKEND / "runs" / "p0" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    summary = summarise(results)
    (out / "results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2), encoding="utf-8")

    md = ["# P0 transcripts\n"]
    for r in sorted(results, key=lambda x: (x["scenario"], x["model"], x["run"])):
        md.append(f"\n## {r['scenario']} | {r['model']} | run {r['run']}\n")
        for t in r["turns"]:
            md.append(f"- Caller: {t['caller']}")
            md.append(f"  - Passenger: {t['reply'] or '[EMPTY]'}" + (f"  **[{t['error']}]**" if t["error"] else ""))
    (out / "transcripts.md").write_text("\n".join(md), encoding="utf-8")

    print(f"{'model':45} {'turns':>5} {'fail':>4} {'ttft_med':>8} {'ttft_p90':>8} {'words_med':>9} {'words_max':>9}")
    for s in summary:
        print(f"{s['model']:45} {s['turns']:>5} {s['failed']:>4} {str(s['ttft_median']):>8} {str(s['ttft_p90']):>8} {str(s['words_median']):>9} {str(s['words_max']):>9}")
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
