# The Last Line

> A caller gets three chances to reach the woman he left behind. An old switchboard connects him to those who remember her, until he must finally speak to her himself.

A voice-first interactive story you play by phone. An operator named Elias answers a closing telephone exchange. You describe the person you are trying to reach, Elias interprets your description and connects you to someone who knew her, and you have three lines.

**Hackathon:** Twilio Voice AI Hackathon, Track 2: The Voice-First NPC
**Deadline:** 2027-01-25 17:00 PT

## Status

Phase 0 (decisions and prompt validation). No call flow is built yet.

| Step | State |
|---|---|
| Story premise | Draft, working baseline (`story/premise.md`) |
| Passenger prompt | v8, tested in text on the chosen model (`story/passenger-prompt.md`) |
| Passenger model | `mistral.mistral-large-3-675b-instruct` on AWS Mantle, chosen from 18 models screened in text for first-token latency and rule-following |
| Elias, Conductor, Stationmaster prompts | Not written |
| Voices, Twilio setup, hosting | Not started (spikes S0 to S5) |

## Repository layout

```
backend/
  app/
    main.py            FastAPI app (health check only so far)
    engine/llm.py      The single LLM adapter (Mantle, OpenAI-compatible)
    voice/filler.py    Latency filler phrases for Elias
    api/ characters/ persistence/ security/   empty packages, filled as built
  scripts/bench_models.py   Plays the test scenarios against models (spike P0)
  tests/               pytest
docs/
  testing.md           Test layers, live-test limits, what is covered and what is waiting
story/
  premise.md           Premise and decisions
  passenger-prompt.md  Passenger prompt, version history and handoff rules
  test-transcripts/    The three test scenarios (cooperative, short-circuit, adversarial)
```

Files the spec proposes but that do not exist yet are created when the work needs them: `config.py`, `frontend/`, `docs/architecture.md`, `docs/call-flow.md`, `docs/setup.md`.

## Stack

- **Voice:** Twilio Programmable Voice + ConversationRelay
- **Backend:** Python 3.11+ / FastAPI
- **LLM:** AWS Bedrock Mantle (OpenAI-compatible), behind `backend/app/engine/llm.py`
- **State:** PostgreSQL on Neon behind a repository interface; in-memory for local tests
- **Hosting:** Vercel first, Lightsail as fallback (spike S0)
- **Visualizer (optional, last):** static page that polls backend state

## Setup

Prerequisites: Python 3.11+. For real calls: an upgraded Twilio account (the free trial does not include Conversation Relay) with the Conversation Relay AI/ML addendum accepted in the Twilio Console.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate       # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env       # macOS/Linux: cp .env.example .env
```

Fill in `.env`. Text-only work (prompts, tests) needs only `MANTLE_BASE_URL` and `MANTLE_API_KEY`. The `.env` file is gitignored; never commit it.

## Common tasks

Run from `backend/`.

```bash
python -m pytest -q                                   # offline tests, no model needed
RUN_LIVE=1 python -m pytest -q -m live                # Passenger behaviour on the real model
uvicorn app.main:app --reload                         # local API at /health
python scripts/bench_models.py --runs 3 --models mistral.mistral-large-3-675b-instruct
```

See `docs/testing.md` for what each test layer covers. The offline tests also run in GitHub Actions (`.github/workflows/tests.yml`).

The benchmark reads `story/passenger-prompt.md` and `story/test-transcripts/`, then writes results to `backend/runs/p0/<timestamp>/`. That output is gitignored.

## Deploy (Vercel)

Real calls need a public `wss://` host. The backend deploys to Vercel as one Python function (`backend/vercel.json`, Python 3.12).

1. In Vercel, import this repository as a new project and set **Root Directory** to `backend`.
2. Add environment variables in the project settings. For the S0 spike only `ENABLE_DIAGNOSTICS=true` is needed; turn it off afterwards.
3. Deploy, then check it from `backend/`: `python scripts/s0_probe.py https://<project>.vercel.app`

On the Hobby plan a function, and so a WebSocket, is closed after 300 seconds.

## License

MIT. See `LICENSE`.
