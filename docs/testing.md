# Testing

Run everything from `backend/`.

```bash
python -m pytest -q                                   # offline suite, about 3 seconds
python -m pytest -q --cov=app --cov-report=term-missing
RUN_LIVE=1 python -m pytest -q -m live                # real model, about a minute
```

On Windows PowerShell set the variable first: `$env:RUN_LIVE="1"`. `LIVE_RUNS` (default 3) sets how many times each scenario is played.

## Layers

| Layer | Files | Needs the model | What it protects |
|---|---|---|---|
| Unit | `test_llm.py`, `test_app_basics.py` | No | Adapter streaming, timing, error handling, text cleanup (including property tests), `/health`, filler phrases |
| Story files | `test_passenger_prompt.py`, `test_scenarios.py` | No | Prompt markers and placeholders, required sections, no quoted sample sentences, version history consistent, scenarios match the owner's decisions |
| Tooling | `test_bench.py`, `test_narrative_checks.py` | No | The benchmark script and the reply checkers, tested on real strings from the P0 transcripts |
| Architecture | `test_architecture.py` | No | Import direction between `engine`, `voice`, `characters`, `persistence`, `security`, `api`; only `engine/llm.py` imports the OpenAI SDK |
| Repo hygiene | `test_repo_hygiene.py` | No | No `.env`, raw run output or caches tracked; secret patterns; env template matches the variables the code reads; README links resolve |
| Narrative (live) | `test_passenger_live.py` | Yes | The Passenger's behaviour on the three scenarios |

Live tests are skipped unless `RUN_LIVE=1`. They are not run in CI.

## How live tests decide

The model is non-deterministic, so live tests check **rates** over several runs, not single replies. Limits come from the P0 benchmark runs:

| Rule | Limit | P0 result (v8) |
|---|---|---|
| Call errors, empty or truncated replies | 0 | 0 |
| Stage directions, line breaks (after `speakable()`) | 0 | 0 |
| States the caller boarded in her first reply | 0 | 0 |
| States the caller boarded, in scenarios with no admission | 6% of replies | 1 to 2 of 96 |
| Invented objects | 2% | 0 |
| Claims to know the Conductor or the exchange | 2% | 0 |
| "Doors" imagery nobody gave her | 5% | 2 of 96 |
| More than one question in a reply | 5% | not measured separately |
| Most repeated sentence | max(6, one in eight replies) | 7 of 96 |
| Scenarios share replies | under 25% | n/a |

Over five full runs of the live suite, four passed cleanly and one had two failures from real model slips. If a limit fails, read the reply first; it may be a real regression, or noise at the edge of the limit.

The checkers (`tests/narrative_checks.py`) are keyword and pattern checks. They catch known failure modes. They cannot judge whether a reply sounds right. That needs a human read of the transcripts.

## Coverage of the planned test categories (functional, state, narrative, voice, demo)

| Spec item | Status |
|---|---|
| 11.1 Functional (inbound call, Elias, transcript, handoff, call end) | Waiting for the call flow (Phase 1). Planned: `test_inbound.py`, `test_relay_ws.py` with a fake Twilio client |
| 11.2 State (three lines, failed connection, duplicate callbacks, exhaustion, isolation) | Waiting for `persistence/` and the line-count logic (Phase 2). Planned: `test_state_transitions.py`, property tests on the line counter, `test_isolation.py` |
| 11.3 Narrative, Passenger | Done in `test_passenger_live.py`: no overheard claims, differs across scenarios, sequence skipped (short-circuit), admission gets a response, ending not forced (no closing-speech check yet) |
| 11.3 Narrative, Elias, Conductor, Stationmaster | Waiting for their prompts |
| 11.4 Voice | Manual: spike S2 (voices), S5 (latency). First-token latency is already measured by `bench_models.py` |
| 11.5 Demo | Manual checklist, written with the demo script |
| Security (Twilio signature validation, cost and abuse limits) | Waiting for `security/`. Planned: `test_signature.py`, `test_limits.py` |

## Adding tests

- A new package under `app/` should get an entry in `FORBIDDEN` in `test_architecture.py`.
- A new environment variable read by the code must be added to `backend/.env.example`, or `test_repo_hygiene.py` fails.
- A new prompt (Elias and the others) should follow the same pattern: markers, one context placeholder, no quoted sample sentences, a version table, and a live test file with limits taken from its first benchmark.
