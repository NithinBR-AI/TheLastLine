# The Last Line

> A caller gets three chances to reach the woman he left behind. An old switchboard connects him to those who remember her, until he must finally speak to her himself.

A voice-first interactive story you play by phone. An operator named Elias answers a closing telephone exchange. You describe the person you are trying to reach, Elias interprets your description and connects you to someone who knew her, and you have three lines.

**Hackathon:** Twilio Voice AI Hackathon, Track 2: The Voice-First NPC
**Deadline:** 2027-01-25 17:00 PT
**Status:** Planning and prompt validation. No call flow is built yet.

## Documents

| File | Purpose |
|---|---|
| `docs/product-spec.md` | Master product, story and implementation spec (baseline, v0.1) |
| `docs/00-platform-findings.md` | What Twilio Conversation Relay can do, with verified and unverified items |
| `docs/01-stack-and-hosting.md` | Stack, hosting options, spikes, and plan |
| `docs/demo-script.md` | Demo script (to be written) |
| `story/` | Character bibles, Passenger prompt, test transcripts (to be written) |

## Stack (planned)

- **Voice:** Twilio Programmable Voice + ConversationRelay
- **Backend:** Python 3.11+ / FastAPI
- **LLM:** AWS Mantle endpoint, behind `backend/app/engine/llm.py`
- **State:** small key-value store behind a repository interface
- **Visualizer (optional, last):** static page that polls backend state

## Setup

Prerequisites: Python 3.11+, an upgraded Twilio account (the free trial does not include Conversation Relay), and the Conversation Relay AI/ML addendum accepted in the Twilio Console.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate       # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env       # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload
```

Real calls need a public `wss://` host. See `docs/01-stack-and-hosting.md`.

## License

MIT. See `LICENSE`.
