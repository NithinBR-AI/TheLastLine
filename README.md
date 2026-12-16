# The Last Line

**Someone left her on a platform. Three lines to find out who.**

A story you play by voice. You call an old telephone exchange on the night it closes. The operator puts you through to the people who remember that night on the platform, one line at a time. Each knows a piece of it. She knows the rest, and she won't say it for you.

**Twilio Voice AI Hackathon, Track 2: The Voice-First NPC** · Built on Twilio Conversation Relay and the Voice JavaScript SDK

---

## Try it live

**[the-last-line-five.vercel.app](https://the-last-line-five.vercel.app)**: open it in Chrome or Edge, use headphones, and allow the microphone. The exchange code is in the Devpost testing instructions; the link given there fills it in for you. A full call takes about five minutes.

Click **Lift the receiver**. Elias, the operator, answers. Tell him who you want to reach, in your own words. For example:

- "Someone who worked on the train that night."
- "Whoever was at the station."
- "Put me through to her."

You have three lines. Say goodbye to someone and you come back to Elias with one line fewer; **End the call** ends everything.

**To see Twilio at work, click Show the wiring** on the switchboard before or during the call. It lists each Twilio event live: the access token and Voice SDK connection, each Conversation Relay session with its voice, every reply time, interruptions and how much was heard, and each handoff. It never shows what anyone said. Talk over anyone you like; they only remember what you let them say.

---

## What it is

Central exchange, the last night on the board. At midnight they switch it to automatic, and the people on these lines go quiet for good.

| Who | Who they are |
|---|---|
| **Elias** | The night operator, on his last shift. Calm, precise, sparing with words. He connects you, keeps count of your lines, and notices what kind of call this is becoming. |
| **The Conductor** | Ran the 22:47 northbound out of platform two. A practical man who has not forgotten what he saw. |
| **The Stationmaster** | Kept the records that night. Methodical; does what people ask of him. |
| **Her** | Stayed on the platform. She only knows what you tell her. |

There is no script to follow. Every call goes differently, depending on who you ask for, how you describe them, and what you say.

## Why it's a voice-first NPC

- **She hears only you.** She is told nothing of your other calls. Anything you learned from the others reaches her only if you say it.
- **Interruptions change memory.** Cut someone off and the app keeps only the part you actually heard (Conversation Relay's `utteranceUntilInterrupt`).
- **The rules hold under pressure.** The things the story depends on are enforced in code, not left to the model: the line count, who can be connected, and what she will and won't say.
- **Short, spoken replies.** Every character speaks in one to three sentences, with no stage directions, and a hard limit keeps silences under 8 seconds.

## Twilio features

| Feature | Where the caller feels it |
|---|---|
| **Voice JavaScript SDK** (2.19.1) | The call runs in the browser; no phone number needed |
| **Access Tokens** with a Voice grant | Each visitor gets a 10-minute token that can only place this call |
| **TwiML App** | Points Twilio at the story when the browser dials |
| **Conversation Relay**, one session per character | The switchboard: each connection is a new line and a new person |
| **Welcome greeting** | Each character's first words, including Elias's opening |
| **Per-session voice** | Each session sets its own text-to-speech voice, so each character can sound like a different person |
| **Interruptions** (`utteranceUntilInterrupt`) | Talk over someone and they remember only what you heard |
| **Non-interruptible lines** | "Putting you through" can't be talked over; the line clicks through |
| **Session end with handoff data**, `<Connect action>` | Hanging up returns you to the exchange, one line fewer |
| **Custom parameters** (`<Parameter>`) | Each new session knows who is on the line and what has happened so far |
| **Reconnect** (`application_reconnect`) | The call stays up if the host drops a socket, though the character's memory of that conversation starts again |
| **Call Message Events** (user-defined messages) | The switchboard on the page moves with the call: the plug follows whoever you are talking to, and a lamp goes dark for each line used. The same channel feeds **Show the wiring**, a live list of the Twilio events on the call |
| **Webhook signature validation** | Every request and WebSocket handshake must come from Twilio |

## How a call works

```
Browser (call page)
  └─ Voice SDK ──► Twilio ──► TwiML App ──► /twiml
                                              └─ <Connect><ConversationRelay>  (Elias)
                                                   ⇅ signed WebSocket /relay
                                                   ⇅ model (one JSON reply per turn)
                                              └─ session ends with a handoff
                                    /twiml/after ◄─┘
                                      └─ next session: the Conductor, the Stationmaster or her
                                           └─ hang up ──► back to Elias, one line fewer
```

1. The page gets a short-lived token from `/token` and places the call through the TwiML App.
2. `/twiml` starts a Conversation Relay session for Elias. Conversation Relay handles speech to text, text to speech, turn-taking and interruptions; our server talks to it over a signed WebSocket.
3. Each caller turn goes to that character's prompt on the model, which replies in a fixed JSON shape: what to say, and whether to connect or hang up.
4. When Elias connects someone, the session ends with a handoff. Twilio requests `/twiml/after`, which starts the next character's session with their own greeting and voice.
5. As each session starts, the server sends a user-defined message on the call (Twilio Call Message Events). The Voice SDK delivers it to the page, which moves the switchboard: who is on the line, and how many lines are used. It carries nothing the caller said.
6. The call's state (lines used, who was asked for, in the caller's own words) travels inside those handoffs and the TwiML parameters. There is no database, and any server instance can take any session. Everything read back in is validated and clamped.

## Model

`mistral.mistral-large-3-675b-instruct` on [AWS Bedrock Mantle](https://aws.amazon.com/bedrock/), an OpenAI-compatible endpoint. Chosen from 18 models screened for first-token latency and rule-following. It is called in JSON mode: without it, 0 of 4 replies were valid JSON; with it, 4 of 4.

Every call goes through one adapter (`app/engine/llm.py`). A turn has an 8-second deadline covering the model call and any retry; past it, the caller hears a short line from the character instead of silence.

## Key design decisions

- **A browser call, not a phone number.** Anyone can play from a web page, free and from anywhere, with no number to dial and no international rates. The Voice SDK carries the same Conversation Relay call a phone would.
- **One Conversation Relay session per character.** Vercel cuts a WebSocket at about 4.5 minutes, so a whole call cannot live on one. Each connection is its own session, which is also what the switchboard is in the story. A session past 3.5 minutes is closed by the character, in character.
- **State travels with the call.** Handoff data and TwiML parameters carry it, so the story needs no database.
- **Fixed lines where the story turns.** The moments the story depends on are written in code, not left to the model.
- **Less context, not more rules.** When a character kept saying something it should not, the fix that held was to stop giving it that information until the right moment.

## Testing

563 offline tests run in GitHub Actions on every push. Live tests check character behaviour against the real model. Scripted full calls are read as transcripts before any story change ships. See [`docs/testing.md`](docs/testing.md).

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
  - `CALL_ACCESS_CODE` (callers enter it on the call page; empty means calling is off)
  - `TTS_PROVIDER` and `VOICE_ELIAS`, `VOICE_CONDUCTOR`, `VOICE_STATIONMASTER`, `VOICE_PASSENGER` (see [Voices](#voices); empty uses the provider's default voice)

### Voices

Each character's Conversation Relay session sets its own ElevenLabs voice, as `<voice ID>-v4-<stability>_<similarity>`: the ElevenLabs v4 model, which Twilio recommends, with stability 0.6 (steady, unhurried delivery) and similarity 0.85 (close to the original voice). A plain voice ID would use the default model for the language (Flash 2.5 for `en-GB`), which is faster but sounded flatter on a live call. Voice IDs come from the ElevenLabs voice search on Twilio's [voice configuration page](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration).

| Character | Voice | Variable and value |
|---|---|---|
| Elias | Daniel: British, steady broadcaster | `VOICE_ELIAS=onwK4e9ZLuTAKqWW03F9-v4-0.6_0.85` |
| The Conductor | George: British, warm | `VOICE_CONDUCTOR=JBFqnCBsd6RMkjVDRZzb-v4-0.6_0.85` |
| The Stationmaster | Old Wizard: older British storyteller | `VOICE_STATIONMASTER=JoYo65swyP8hH6fVMeTO-v4-0.6_0.85` |
| Her | Lily: British, warm, clear | `VOICE_PASSENGER=pFZP5JQG7iQjIQuC4Bku-v4-0.6_0.85` |

With `TTS_PROVIDER=ElevenLabs` and `TTS_LANGUAGE=en-GB` (the default). The language applies to speech output only, so the v4 voices keep their British accents; speech recognition keeps its default, so callers with any accent are understood. If a voice loses its accent or two voices blur, set that one back to its plain ID, or lower its stability (for example `-v4-0.45_0.85`).

### Common tasks

Run from `backend/`.

```bash
python -m pytest -q                       # offline tests, no model or Twilio needed
RUN_LIVE=1 python -m pytest -q -m live    # character behaviour on the real model
uvicorn app.main:app --reload             # local server: /health, /call
```

On Windows PowerShell set `$env:RUN_LIVE="1"` first.

### Deploy (Vercel)

1. Import this repository in Vercel and set **Root Directory** to `backend`. `backend/vercel.json` sets the region and time limit.
2. Add the environment variables above under **Settings > Environment Variables**, then redeploy.
3. Point the TwiML App's Voice Request URL at `https://<project>.vercel.app/twiml`.
4. Open `https://<project>.vercel.app/call`. Use the production domain; deployment-specific URLs are behind Vercel's login.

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
      story.py             Lines, connections, handoffs, fixed lines
      guards.py            Story rules enforced in code
    voice/
      conversation_relay.py  One Conversation Relay session
      call_messages.py     Switchboard and wiring updates to the caller's page (Call Message Events)
      twiml.py             TwiML returned to Twilio
    security/twilio_validation.py  Twilio signature checks
    static/                The call page (call.html, call.js, call.css)
    static_files.py        Static files that browsers re-check on every load
  scripts/                 Model benchmark and host probe
  tests/                   pytest, offline and live
docs/testing.md            What the tests cover and how live tests decide
story/premise.md           The story and its decisions (spoilers)
```

## License

MIT. See `LICENSE`.

---

<details>
<summary><strong>How the story works (spoilers: play it first)</strong></summary>

<br>

**The caller is the man.** He boarded the train and left her on the platform, though nothing tells him so. The call is built so that he works it out himself.

**Three turns, one per line:**

1. **The Conductor raises the question.** She never boarded. She raised one hand as the train left. One man ran on last and stood at the window looking back the whole way out. He never knew who that was. Then he asks the caller whether she got home all right: he held the doors for her, and has wondered ever since.
2. **The Stationmaster points it at the caller.** Someone came to meet her and got on the train. She left word for him, if he ever asked for her: she wasn't missing; she was where she chose to be. Then: nobody has ever asked for her. Until tonight. And he asks the caller what made them ask for her now.
3. **She makes him say it, then turns it round.** She knows his voice. She won't say who the man was. Once he says it, or only asks whether it was him, she tells him what he didn't know: she saw him stop, and the raised hand was for him. He thought he left her. She let him go. If he asks why, she says it once: she would not wave over a man who had to stop and think about it. Then she ends the call herself, with one last line of her own. She let him go once; she lets him go again.

Elias, the first time the caller comes back to him, says the one thing about himself he ever says: forty years of putting people through, and he has never once heard how it ended. After two lines spent on the others, he says that people who call on the last night usually already know who they want.

**What holds it together, in code:**

- **The app owns her stage.** Her part of the call is a small state machine (`engine/her.py`): before the guess; asked who left her there (his third line); the last hint (his fifth, or as her last word if he says goodbye first); told; three replies of her own; the closing (with her reason first, if he asks why and has not heard it). The session stores the stage, so it is never read back from her words, and talking over her cannot change it.
- **The lines that must land are fixed.** The reversal ("Yes. You stopped at the entrance. I raised my hand, and it was for you. I let you go."), the last hint and her closing are spoken by the app, like Elias's return lines, the moment the stage calls for them. If he only got there after the hint, the reversal begins "You had to be told." If he spoke to the Stationmaster, her closing answers the message he was given.
- **Her model only talks between the beats,** given a small core prompt plus the one block for her stage. Before the guess the reversal facts do not exist in her prompt at all; after it the before-guess rules do not.
- **Three ways to hear the guess.** Speech recognition garbles the line that matters most ("Was it me?" once arrived as "Oh, with me?"). The app counts a guess when its patterns match his line, when a short answer with "me" follows her asking who it was, or when her own model, reading the conversation, judges that he has guessed. Any of them sends the fixed reversal.
- **A guard on her replies.** Before the guess, a sentence that tells him what he did is retried once with a correction, then removed. She never asks who is calling, and never says he knows her voice.
- **Fixed lines for Elias too.** His return lines, his own line and the observation after two lines are written in code, and the line number he names when he connects is corrected to the one actually used.
- **Her context is a neutral line.** She is never given the caller's words to Elias, because she read them back.

The full premise and every decision behind it: [`story/premise.md`](story/premise.md). Each prompt keeps a change log with the transcript evidence for every version.

</details>
