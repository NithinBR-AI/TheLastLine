# The Last Line

**Someone left her on a platform. Three lines to find out who.**

A story you play by voice. You call an old telephone exchange on the night it closes. The operator puts you through to the people who remember that night on the platform, one line at a time. Each knows a piece of it. She knows the rest, and she won't say it for you.

**Twilio Voice AI Hackathon, Track 2: The Voice-First NPC** · Built on Twilio Conversation Relay, the Voice JavaScript SDK and Programmable Voice

![The Last Line architecture: one call, one Conversation Relay session per person, handoffs between them](docs/architecture.png)

*Source of the diagram: [`docs/architecture.html`](docs/architecture.html). Spoiler-free.*

---

## Try it live

A full call takes about five minutes. There are two ways in.

**1. In the browser (recommended): [the-last-line-five.vercel.app](https://the-last-line-five.vercel.app)**
- Open it in Chrome or Edge, put on headphones, and allow the microphone when asked.
- The exchange code is in the Devpost testing instructions. The link given there fills it in for you.
- This is the full experience: the switchboard moves with the call, and **Show the wiring** lists the Twilio events live (see [See Twilio at work](#see-twilio-at-work)).

**2. Also reachable by phone**
- A US phone number is given in the Devpost testing instructions. Its incoming calls go to the same `/twiml` as the browser and start the same Conversation Relay sessions.
- The browser is the path played end to end in testing; the phone line has been checked with signed test requests to its webhook.
- There is no page on a phone call, so the switchboard and the wiring panel are browser only.

**Playing:**
1. Elias, the operator, answers. Tell him out loud who you want to reach, in your own words. For example: "Someone who worked on the train that night.", "Whoever was at the station." or "Put me through to her."
2. You have three outside lines. Say goodbye to someone and you come back to Elias with one line fewer. **End the call** ends everything.
3. Talk over anyone you like. They stop, and they only remember what you let them say.

---

## See Twilio at work

**Show the wiring** is a switch on the switchboard, off by default so players stay in the story. Click it before or during a browser call, and it lists what Twilio is doing on your call as it happens:

| Entry | What it shows |
|---|---|
| **Access Token** | The page got a token with a Voice grant: outgoing calls only, valid for 10 minutes |
| **Voice SDK** | The device is ready (Opus, then PCMU), it dials the TwiML App over WebRTC, the call connects, the call ends |
| **Conv. Relay** | Each Conversation Relay session as it starts: which character, their ElevenLabs voice and the speech language. A reconnect after a dropped socket shows here too |
| **Reply** | How long each answer took, and whether the character had to fall back on a short line because the model was too slow |
| **Interruption** | You talked over someone, and how much of their line you actually heard |
| **&lt;Connect&gt;** | A session ending with a handoff: put through, goodbye, time limit or call finished; where it goes next; and whether the last line could be talked over |

It never shows what anyone said, or where the story has got to.

**The switchboard moves with the call.** As each session starts, the plug moves to whoever you are talking to (the fourth, unmarked jack is her), and a lamp goes dark for each line you use. Before a call, the three lamps burn low; the third flickers.

Both are fed by **Twilio Call Message Events**: the server sends a user-defined message on the call, and the Voice SDK hands it to the page.

---

## The story

Central exchange, the last night on the board. At midnight they switch it to automatic, and the people on these lines go quiet for good.

| Who | Who they are |
|---|---|
| **Elias** | The night operator, on his last shift. Calm, precise, sparing with words. He connects you, keeps count of your lines, and notices what kind of call this is becoming. |
| **The Conductor** | Ran the 22:47 northbound out of platform two. A practical man who has not forgotten what he saw. |
| **The Stationmaster** | Kept the records that night. Methodical; does what people ask of him. |
| **Her** | Stayed on the platform. She only knows what you tell her. |

There is no script to follow. Every call goes differently, depending on who you ask for, how you describe them, and what you say. The night can end three ways, and which one you reach is up to you.

### Why it's a voice-first NPC

- **She hears only you.** She is told nothing of your other calls. Anything you learned from the others reaches her only if you say it.
- **The characters want something from you.** She waits for you to say what only you can say. The witnesses ask you questions of their own.
- **Interruptions change memory.** Cut someone off and the app keeps only the part you actually heard (Conversation Relay's `utteranceUntilInterrupt`).
- **Speech is messy, and the story allows for it.** Speech recognition garbles short lines; the moments that matter are recognised more than one way, and the operator treats unknown words as line noise.
- **The rules hold under pressure.** The things the story depends on are enforced in code, not left to the model: the line count, who can be connected, what she will and won't say, and when the story turns.
- **Short, spoken replies.** One to three sentences and no stage directions. Each reply has an 8-second deadline; past it, the character says a short line instead of leaving silence.

---

## What's built

### Twilio features

| Feature | Where the caller feels it |
|---|---|
| **Voice JavaScript SDK** (2.19.1) | The call runs in the browser over WebRTC, from anywhere, at no cost to the caller |
| **Access Tokens** with a Voice grant | Each visitor gets a 10-minute token that can only place this call |
| **TwiML App** | Points Twilio at the story when the browser dials |
| **Programmable Voice phone number** | Also reachable by phone: the number's incoming calls go to the same `/twiml`. Page updates are sent only to browser callers (`client:` in the setup's `from`) |
| **Conversation Relay**, one session per character | The switchboard: each connection is a new line and a new person |
| **Welcome greeting** | Each character's first words, including Elias's opening |
| **Per-session voice** (ElevenLabs v4 with stability and similarity) | Each character sounds like a different person |
| **Speech language** (`ttsLanguage="en-GB"`) | The voices keep their British accents. Only speech output is set; speech recognition stays on US English |
| **Speech recognition** (`transcriptionProvider`, `speechModel`, `hints`) | Pinned to Deepgram `nova-3-general` rather than the account default, and biased toward the words this story needs: "Was it me", conductor, stationmaster, platform two, northbound, marked absent, the word. When a line still arrives garbled, the characters work out what the caller meant and only ask them to repeat if it is truly unclear; a misheard name ("contractor", "station master") still reaches the right person |
| **Interruptions** (`utteranceUntilInterrupt`) | Talk over someone and they remember only what you heard |
| **Non-interruptible lines** | "Putting you through" can't be talked over; the line clicks through |
| **`<Play>` before a session** | A short sound before each connection: a train whistle for the Conductor, a station chime for the Stationmaster, wind for her, and a switchboard click when you come back to Elias. The call itself opens straight into Elias. Made from scratch by `scripts/gen_sounds.py`, served by the app |
| **Session end with handoff data**, `<Connect action>` | Saying goodbye returns you to the exchange, one line fewer |
| **Custom parameters** (`<Parameter>`) | Each new session knows who is on the line and what has happened so far |
| **Reconnect** (`application_reconnect`) | The call stays up if the host drops a socket, though the character's memory of that conversation starts again |
| **Call Message Events** (user-defined messages) | The switchboard and **Show the wiring** move with the call |
| **Webhook signature validation** | Every request and WebSocket handshake must come from Twilio |

### The call page

- **How to play** above the code field: what to do, an example line to say, and that saying goodbye is how you leave a line.
- **The switchboard:** three line lamps, four jacks, and a departure board showing the 22:47.
- **Show the wiring:** the live list of Twilio events described above.
- **The station clock** reads 23:52 when you open the page and runs toward midnight, the same for every visitor in every time zone.
- **A link that fills in the code** (`/call#<code>`). The part after `#` is never sent to the server, and the page clears it from the address bar.
- **End the call** ends the whole call. Saying goodbye leaves only the current line.

### The story engine

- **Each character is a prompt plus a fixed reply format.** The model answers in JSON (what to say, and whether to connect or hang up), which the app acts on.
- **Fixed lines where the story turns.** Elias's opening and return lines, and the lines that must land in her call, are spoken by the app, not written by the model.
- **The app owns where the story has got to.** It is stored with the call, never read back from what a character said, so talking over someone cannot change it.
- **State travels with the call.** Lines used and who was asked for ride inside the handoffs and TwiML parameters. There is no database, and any server instance can take any session.
- **Guards on what she says.** A reply that gives too much away too early is asked for once more, then trimmed.
- **No dead air.** Each turn has an 8-second deadline; past it, the character says "The line crackled. Say that again?"
- **No dropped calls.** A session past three and a half minutes is closed by the character, in character ("The line is fading. I'll have to let you go."), before the host would cut it.

---

## How a call works

The diagram at the top shows the whole flow. Step by step:

1. In the browser, the page gets a short-lived token from `/token` and places the call through the TwiML App. On the phone, the number's incoming calls go to the same place.
2. `/twiml` starts a Conversation Relay session for Elias. Conversation Relay handles speech to text, text to speech, turn-taking and interruptions; our server talks to it over a signed WebSocket.
3. Each caller turn goes to that character's prompt on the model, which replies in a fixed JSON shape.
4. When Elias connects someone, the session ends with a handoff. Twilio requests `/twiml/after`, which plays a short sound and then starts the next character's session with their own greeting and voice.
5. As each session starts, and on every reply, interruption and handoff, the server sends a user-defined message on the call. The Voice SDK delivers it to the page, which moves the switchboard and adds to the wiring list. It carries nothing the caller said.
6. Everything read back in from Twilio is signature-checked, validated and clamped.

## Model

`mistral.mistral-large-3-675b-instruct` on [AWS Bedrock Mantle](https://aws.amazon.com/bedrock/), an OpenAI-compatible endpoint. Chosen from 18 models screened for first-token latency and rule-following. It is called in JSON mode: without it, 0 of 4 replies were valid JSON; with it, 4 of 4. Every call goes through one adapter (`app/engine/llm.py`).

## Key design decisions

- **The browser first, a phone number too.** In the browser anyone can play free from anywhere, with no number to dial and no international rates, and the switchboard and wiring panel make the Twilio work visible. The phone number is for judges who would rather dial; it is wired to the same Conversation Relay call.
- **One Conversation Relay session per character.** Vercel cuts a WebSocket at about 4.5 minutes, so a whole call cannot live on one. Each connection is its own session, which is also what the switchboard is in the story.
- **State travels with the call.** Handoff data and TwiML parameters carry it, so the story needs no database.
- **Code owns the plot; the model plays the part.** Asking one model call to act, keep track of the story and obey every rule failed in ways each new rule only moved. The app now decides where the story is and speaks the lines that must land; the model only talks between them.
- **Less context, not more rules.** When a character kept saying something it should not, the fix that held was to stop giving it that information until the right moment.

## Testing

497 offline tests run in GitHub Actions on every push. Live tests play whole calls with scripted callers against the real model (`scripts/story_probe.py`), and those transcripts are read before a story change ships, and real calls are checked against a step-by-step script, read back from the transcripts that `LOG_TRANSCRIPTS` writes to the server log. See [`docs/testing.md`](docs/testing.md).

---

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
  - `CALL_ACCESS_CODE` (callers enter it on the call page; empty means browser calling is off)
  - `TTS_PROVIDER`, `TTS_LANGUAGE` and `VOICE_ELIAS`, `VOICE_CONDUCTOR`, `VOICE_STATIONMASTER`, `VOICE_PASSENGER` (see [Voices](#voices))
  - `LOG_TRANSCRIPTS` (`true` writes what each caller says and each reply to the server log, so calls can be reviewed; default `false`. The live deployment has it on, and the Devpost testing instructions say so)
- For the phone line, buy a Twilio number with voice and set its **A call comes in** webhook to `https://<your-host>/twiml`, HTTP POST.

### Voices

Each character's Conversation Relay session sets its own ElevenLabs voice, as `<voice ID>-v4-<stability>_<similarity>`: the ElevenLabs v4 model, which Twilio recommends, with stability 0.6 (steady, unhurried delivery) and similarity 0.85 (close to the original voice). A plain voice ID would use the default model for the language (Flash 2.5 for `en-GB`), which is faster but sounded flatter on a live call. Voice IDs come from the ElevenLabs voice search on Twilio's [voice configuration page](https://www.twilio.com/docs/voice/conversationrelay/voice-configuration).

| Character | Voice | Variable and value |
|---|---|---|
| Elias | Daniel: British, steady broadcaster | `VOICE_ELIAS=onwK4e9ZLuTAKqWW03F9-v4-0.6_0.85` |
| The Conductor | George: British, warm | `VOICE_CONDUCTOR=JBFqnCBsd6RMkjVDRZzb-v4-0.6_0.85` |
| The Stationmaster | Old Wizard: older British storyteller | `VOICE_STATIONMASTER=JoYo65swyP8hH6fVMeTO-v4-0.6_0.85` |
| Her | Lily: British, warm, clear | `VOICE_PASSENGER=pFZP5JQG7iQjIQuC4Bku-v4-0.6_0.85` |

With `TTS_PROVIDER=ElevenLabs` and `TTS_LANGUAGE=en-GB` (the default). If a voice loses its accent or two voices blur, set that one back to its plain ID, or lower its stability (for example `-v4-0.45_0.85`).

### Common tasks

Run from `backend/`.

```bash
python -m pytest -q                       # offline tests, no model or Twilio needed
RUN_LIVE=1 python -m pytest -q -m live    # character behaviour on the real model
python scripts/story_probe.py             # whole scripted calls on the real model, as transcripts
uvicorn app.main:app --reload             # local server: /health, /call
```

On Windows PowerShell set `$env:RUN_LIVE="1"` first.

### Deploy (Vercel)

1. Import this repository in Vercel and set **Root Directory** to `backend`. `backend/vercel.json` sets the region and time limit.
2. Add the environment variables above under **Settings > Environment Variables**, then redeploy.
3. Point the TwiML App's Voice Request URL, and the phone number's incoming-call webhook, at `https://<project>.vercel.app/twiml`.
4. Open `https://<project>.vercel.app/call`. Use the production domain; deployment-specific URLs are behind Vercel's login.

## Repository layout

```
backend/
  app/
    main.py                FastAPI app
    config.py              Settings from environment variables
    api/inbound.py         /call, /token, /twiml, /twiml/after, /relay
    characters/
      prompts/             One prompt per character, with version history
      registry.py          Characters, greetings, voice settings, speech hints
      protocol.py          The reply format the app expects from the model
    engine/
      llm.py               The single adapter for the model (AWS Bedrock Mantle)
      turns.py             One conversation turn: ask, read the reply, decide
      story.py             Lines, connections, handoffs, Elias's fixed lines
      her.py               Her part of the call: the stage, and the lines that must land (spoilers)
      guards.py            Story rules enforced in code
    voice/
      conversation_relay.py  One Conversation Relay session
      call_messages.py     Switchboard and wiring updates to the caller's page (Call Message Events)
      twiml.py             TwiML returned to Twilio
    security/twilio_validation.py  Twilio signature checks
    static/                The call page (call.html, call.js, call.css) and the handoff sounds (sounds/)
    static_files.py        Static files that browsers re-check on every load
  scripts/story_probe.py   Whole calls with scripted callers, on the real model (spoilers)
  scripts/gen_sounds.py    Makes the handoff sounds into app/static/sounds
  tests/                   pytest, offline and live
docs/testing.md            What the tests cover, and the scripts for test calls (spoilers)
docs/architecture.html     Architecture diagram (source); architecture.png is its render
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

**Three endings:**

1. **He works it out.** He says it, or asks whether it was him, and she tells him the raised hand was for him. A few lines later she closes the call herself: she sat under the clock until the lights went out, then went home. If he spoke to the Stationmaster, she answers the message instead: she went home that night, and she is where she chose to be.
2. **He reaches her but never says it.** On his fifth line, or sooner if he says goodbye, she gives him the last hint: "The man I waited for had your voice." If he still doesn't say it, he leaves without the reversal.
3. **He never asks for her.** All three lines go to the witnesses, and Elias closes the night: "That's the last line dark. Nearly midnight. You never did ask for her."

Elias, the first time the caller comes back to him, says the one thing about himself he ever says: forty years of putting people through, and he has never once heard how it ended. After two lines spent on the others, he says that people who call on the last night usually already know who they want.

**What holds it together, in code:**

- **The app owns her stage.** Her part of the call is a small state machine (`engine/her.py`): before the guess; asked who left her there (his third line); the last hint (his fifth, or as her last word if he says goodbye first); told; three replies of her own; the closing (with her reason first, if he asks why and has not heard it). The session stores the stage, so it is never read back from her words, and talking over her cannot change it.
- **The lines that must land are fixed.** Her question ("Who do you think left me there?"), the reversal ("Yes. You stopped at the entrance. I raised my hand, and it was for you. I let you go."), the last hint and her closing are spoken by the app, like Elias's return lines, the moment the stage calls for them. If he only got there after the hint, the reversal begins "You had to be told." If he spoke to the Stationmaster, her closing answers the message he was given.
- **Her model only talks between the beats,** given a small core prompt plus the one block for her stage. Before the guess the reversal facts do not exist in her prompt at all; after it the before-guess rules do not.
- **Three ways to hear the guess.** Speech recognition garbles the line that matters most ("Was it me?" once arrived as "Oh, with me?"). The app counts a guess when its patterns match his line, when a short answer with "me" follows her asking who it was, or when her own model, reading the conversation, judges that he has guessed. Any of them sends the fixed reversal.
- **A guard on her replies.** Before the guess, a sentence that tells him what he did is retried once with a correction, then removed. She never asks who is calling, and never says he knows her voice.
- **Fixed lines for Elias too.** His return lines, his own line and the observation after two lines are written in code, and the line number he names when he connects is corrected to the one actually used.
- **Her context is a neutral line.** She is never given the caller's words to Elias, because she read them back.

The full premise and every decision behind it: [`story/premise.md`](story/premise.md). Each prompt keeps a change log with the transcript evidence for every version.

</details>
