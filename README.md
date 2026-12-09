# The Last Line

> You left without a word. Now the exchange is closing. Three lines left, and the people who remember that day are still on the line. So is she.

A story you play by voice. You call an old telephone exchange on its last night. Elias, the operator, answers. You describe who you want to reach, and he puts you through: to the conductor of the train that left that day, to the stationmaster who stayed behind, or to her. You have three lines.

The story is about avoidance. You can ask for her at any time; most callers ask for the people who knew things about her instead. She only knows what you tell her.

**Hackathon:** Twilio Voice AI Hackathon, Track 2: The Voice-First NPC. **Deadline:** 2027-01-25, 17:00 PT.

## Status

| Part | State |
|---|---|
| Story premise | Working draft (`story/premise.md`) |
| Characters | Elias v7, Conductor v2, Stationmaster v2, Passenger v9 (`backend/app/characters/prompts/`) |
| Routing, three lines, handoffs between characters | Built and tested against the real model |
| Browser calling (Twilio Voice SDK + Conversation Relay) | Built; not yet tried on a live Twilio call |
| Hosting | Vercel, checked for Python WebSockets (spike S0) |
| Voices | Provider defaults; per-character voices not chosen yet |
| Live call board (visualizer) | Board drawn on the call page; live data not wired yet |

## How it works

1. The caller opens `/call` and clicks **Lift the receiver**. The page gets a short-lived Voice SDK token from `/token` and calls our TwiML App through Twilio.
2. Twilio requests `/twiml`, which starts a Conversation Relay session for Elias. Conversation Relay turns speech into text and back, and handles turn-taking and interruptions; our server talks to it over a signed WebSocket (`/relay`).
3. Each caller turn goes to the character's prompt on the model. The model replies in a fixed JSON shape (what to say, and whether to connect or hang up), which the app acts on.
4. When Elias connects someone, the session ends with a handoff. Twilio requests `/twiml/after`, which starts the next character's session with their own greeting and voice. When they hang up, the caller returns to Elias with one line fewer.
5. The call's state (lines used, who was asked for, in the caller's words) travels with the call inside those handoffs, so no database is needed and any server instance can take any session. Anything read back in is validated.

Rules the story depends on are enforced in code, not only in prompts: the line count, who can be connected, and two of her rules (she never says what the caller did before he says it, and never asks who is calling).

Every Twilio request and WebSocket handshake is checked against Twilio's signature. Calling stays off until an access code is set.

## Repository layout

```
backend/
  app/
    main.py                FastAPI app
    config.py              Settings from environment variables
    api/inbound.py         /call, /token, /twiml, /twiml/after, /relay
    api/diagnostics.py     Host checks from spike S0 (off by default)
    characters/
      prompts/             One prompt per character, with version history
      registry.py          Characters, greetings, voice settings
      protocol.py          The reply format the app expects from the model
    engine/
      llm.py               The single adapter for the model (AWS Bedrock Mantle)
      turns.py             One conversation turn: ask, read the reply, decide
      story.py             Lines, connections, handoffs between sessions
      guards.py            Story rules enforced in code
    voice/
      conversation_relay.py  One Conversation Relay session
      twiml.py             TwiML returned to Twilio
    security/twilio_validation.py  Twilio signature checks
    static/                The call page (call.html, call.js, call.css)
    static_files.py        Static files that browsers re-check on every load
  scripts/                 Model benchmark (P0) and host probe (S0)
  tests/                   pytest, offline and live
docs/testing.md            What the tests cover and how live tests decide
story/
  premise.md               Premise and story decisions
  test-transcripts/        The three caller scenarios used to test her
```

## Stack

- **Voice:** Twilio Programmable Voice, Conversation Relay, Voice JavaScript SDK 2.19.1 in the browser
- **Backend:** Python 3.12, FastAPI
- **Model:** `mistral.mistral-large-3-675b-instruct` on AWS Bedrock Mantle (OpenAI-compatible), chosen from 18 models screened for first-token latency and rule-following
- **State:** carried with the call; no database
- **Hosting:** Vercel, one Python function in US East

## Setup

Requires Python 3.12.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate       # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env       # macOS/Linux: cp .env.example .env
```

Fill in `backend/.env`; every variable is described in `.env.example`. Never commit `.env` (it is gitignored).

- Tests and prompt work need only `MANTLE_BASE_URL` and `MANTLE_API_KEY`.
- Real calls also need an upgraded Twilio account with the Conversation Relay AI/ML addendum accepted, and:
  - `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` (Console home page)
  - `TWILIO_API_KEY_SID`, `TWILIO_API_KEY_SECRET` (a Standard API key)
  - `TWILIO_TWIML_APP_SID` (a TwiML App whose Voice Request URL is `https://<your-host>/twiml`, method POST)
  - `CALL_ACCESS_CODE` (callers enter it on `/call`; empty means calling is off)

## Common tasks

Run from `backend/`.

```bash
python -m pytest -q                       # offline tests, no model or Twilio needed
RUN_LIVE=1 python -m pytest -q -m live    # character behaviour on the real model
uvicorn app.main:app --reload             # local server: /health, /call
```

On Windows PowerShell set `$env:RUN_LIVE="1"` first. See `docs/testing.md` for what each layer covers. The offline tests run in GitHub Actions (`.github/workflows/tests.yml`).

## Deploy (Vercel)

1. Import this repository in Vercel and set **Root Directory** to `backend`. `backend/vercel.json` sets the region and time limit.
2. Add the environment variables above under **Settings > Environment Variables**, then redeploy.
3. Point the TwiML App's Voice Request URL at `https://<project>.vercel.app/twiml`.
4. Open `https://<project>.vercel.app/call`. Use the production domain; deployment-specific URLs are behind Vercel's login.

On the Hobby plan a WebSocket is cut off at about 4.5 minutes. Each conversation is its own Conversation Relay session, and a session longer than 3.5 minutes (`MAX_SESSION_SECONDS`) is closed by the app with a line from the character before the host would cut it.

## License

MIT. See `LICENSE`.
