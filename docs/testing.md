# Testing

Run from `backend/`.

```bash
python -m pytest -q                                      # offline suite, a few seconds
python -m pytest -q --cov=app --cov-report=term-missing
RUN_LIVE=1 python -m pytest -q -m live                   # real model, about a minute
```

On Windows PowerShell set `$env:RUN_LIVE="1"` first. `LIVE_RUNS` (default 3) sets how many times each live case is played. Live tests need `MANTLE_BASE_URL` and `MANTLE_API_KEY`, are skipped otherwise, and are not run in CI.

## Layers

| Layer | Files | Needs the model | What it protects |
|---|---|---|---|
| Model adapter | `test_llm.py` | No | Streaming, timing, error handling, JSON mode, text cleanup (including property tests) |
| Call state | `test_story.py` | No | Three lines; a connection uses one, a failed one does not; no connection after the last line; repeated handoffs never use another line; malformed or tampered state is clamped (property-tested) |
| Turns | `test_turns.py` | No | Reading the model's JSON reply; connecting, hanging up, ending the call; one retry on an unusable reply; time-limit handoffs |
| Her rules in code | `test_guards.py` | No | She never says what the caller did before he says it, and never asks who is calling: the reply is asked for again once, then the breaking sentence is removed |
| Characters | `test_characters.py`, `test_passenger_prompt.py` | No | Prompt markers and placeholders, no quoted sample lines, version history consistent, key rules present |
| Relay session | `test_conversation_relay.py` | No | Greeting, replies, superseded replies, interruptions keep only what was heard, handoff after the last line, time limit |
| Calling routes | `test_inbound.py` | No | Twilio signatures on every request and handshake, access code and token grants, TwiML for each character, handoffs to the next session, the call page never naming her |
| App basics | `test_app_basics.py` | No | `/health` answers; unknown routes are 404 |
| Host checks | `test_diagnostics.py` | No | Spike S0 routes are off by default and never return sensitive headers |
| Architecture | `test_architecture.py` | No | Import direction between packages; only `engine/llm.py` imports the OpenAI SDK; the app runs without local-only tools |
| Repo hygiene | `test_repo_hygiene.py` | No | No secrets, `.env`, caches or run output tracked; `.env.example` lists exactly the variables the code reads; README paths exist |
| Scenarios and tooling | `test_scenarios.py`, `test_bench.py`, `test_narrative_checks.py` | No | The three caller scenarios, the benchmark script, and the reply checkers used by live tests |
| Elias, live | `test_elias_live.py` | Yes | Routing on the spec's lines, loose descriptions and speech-recognition slips; no connection without a description; never names her; never hints at story facts |
| Her, live | `test_passenger_live.py` | Yes | Her behaviour on the three scenarios, through the same path as a real call (JSON replies and her guards) |

## How live tests decide

The model is not deterministic, so live tests check **rates** over several runs rather than single replies:

| Rule | Limit |
|---|---|
| Elias routes correctly | at least 85% |
| Elias connects with no description given | at most one run in three |
| Elias calls her "the passenger" | never |
| Unusable replies (after one retry) | at most 3% |
| She says what the caller did, before he admits it | in her first reply never; otherwise at most 6% |
| She claims to know another call, invents objects | at most 2% each |
| Stage directions or line breaks reach speech | never |
| Most repeated sentence across her calls | at most one reply in eight |

If a live test fails, read the reply before changing a limit. It may be a real regression, or noise at the edge of a limit. The checkers in `tests/narrative_checks.py` and `app/engine/guards.py` match known failure patterns; they cannot judge whether a reply sounds right. That needs a person reading transcripts.

## Not covered yet

- A live Twilio call: real speech-to-text, voices, latency, and whether a last line finishes playing before a session ends.
- Many callers at once. When 30 or more conversations ran at the same time, the model endpoint returned errors; callers then hear the fallback line.
- The live call board (visualizer) on the call page.

## Adding tests

- A new package under `app/` gets an entry in `FORBIDDEN` in `test_architecture.py`.
- A new environment variable read by the code must be added to `backend/.env.example`, or `test_repo_hygiene.py` fails.
- A new or changed prompt keeps the markers, one `{{context}}` placeholder, no quoted sample lines and a version row; add its tricky phrasings to the matching live test.
