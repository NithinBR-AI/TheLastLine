# The Last Line: Platform Findings

Date: 2026-12-08. Purpose: confirm what Twilio Conversation Relay (CR) can do for the design in `product-spec.md` before building.
Status key: **Confirmed** = read in Twilio or vendor docs. **Secondary** = from a non-official source or search snippet. **Unverified** = must be tested in a spike.

## 1. Hackathon constraints

| Item | Finding |
|---|---|
| Deadline | 2027-01-25 17:00 PT. Judging 2027-02-04 to 02-16. Winners 2027-02-19. |
| Track | Track 2: Voice-First NPC. Prizes: 1st $7,500, 2nd $3,000. Honorable mentions $1,500 x6. |
| Judging | Five equal criteria: Technological Implementation, Design, Potential Impact, Innovation/Idea, Presentation. |
| Track 2 guidance | A character that improvises, remembers past conversations, never breaks character, and gets better over time. |
| Submission | Working agent, text description, public repo with open-source license visible in the repo About section, YouTube demo under 3 min (live call in first 10 to 15 s), phone number or hosted trigger/link, optional architecture write-up. |
| Judge access | Must be free and unrestricted for the judging period. A browser link is probably acceptable. Confirm with the hackathon manager or Discord. |
| Credits | Twilio $25 promo covers Twilio usage only. Conversation Relay requires an upgraded account. |
| Budget | Twilio $25 plus the owner's AWS credits ($150, valid 2 years). No other spend. |

## 2. Conversation Relay capabilities (all Confirmed from Twilio docs unless noted)

### Setup and security
- Console prerequisite: Voice > Settings > Privacy & Security, accept the Predictive and Generative AI/ML Features Addendum.
- TwiML: `<Connect><ConversationRelay url="wss://..." />`. The WebSocket must be `wss://`.
- Twilio sends `X-Twilio-Signature` on the WebSocket handshake. Validate it.
- `<Parameter>` children pass custom values, which arrive in `setup` as `customParameters`. Use them to pass the character and session IDs.
- `<Connect action="...">` receives a request when the session ends, with `SessionId`, `SessionStatus`, `SessionDuration`, and `HandoffData` if the server sent an `end` message with handoff data.

### Messages from Twilio
`setup`, `prompt` (`voicePrompt`, `lang`, `last`), `dtmf`, `interrupt` (`utteranceUntilInterrupt`, `durationUntilInterruptMs`), `info`, `error`.

### Messages to Twilio
`text` (`token`, `last`, optional `lang`, optional `interruptible`), `play` (`source`, `loop`, `preemptible`, `interruptible`), `sendDigits`, `language`, `config`, `hints`, `end`.

### Features that matter for The Last Line
| Feature | Use |
|---|---|
| `config` message, mid-call | Change `voice` and `ttsProvider` for the active language without ending the call. Synthesis changes apply to the next text sent. Updates are atomic, rate limited, and ten consecutive invalid messages close the connection. |
| `play` message | Switchboard clicks or a connection tone between characters. Format and hosting limits are Unverified. |
| `end` with handoff data plus `<Connect action>` | Ends one session and lets the server return TwiML for the next one. Handoff data arrives as `HandoffData`. |
| Per-message `interruptible` | Elias can speak a line the caller cannot talk over (for example the line count). |
| `interrupt.utteranceUntilInterrupt` | Characters can react to being cut off, knowing what was heard. |
| `interruptSensitivity`, `ignoreBackchannel`, `echoPromptFiltering` | Reduce false interrupts. |
| Turn Detection (`turnDetection`, `turnMinSilence`, `speechTimeout`) | Useful because the caller will pause and hesitate in an emotional story. Toggle mid-call. |
| `applicationReconnect="true"` | After a WebSocket drop, Twilio keeps the call and reconnects with `setup.connectionType: "reconnect"` (up to 3 attempts per drop, 5 per call, 500 events or 10 s buffered). Load state by `sessionId`. |
| Silence handling | A `prompt` is only sent after the caller speaks. The server needs its own silence timer. Important for a hesitant caller. |
| TTS providers | `ElevenLabs` (default, v4 recommended, audio tags like `[sighs]`), `Google`, `Amazon`. Chosen by `ttsProvider` and `voice` in TwiML. No separate vendor account is needed. Whether ElevenLabs is included in the $0.07 minute is Unverified. |
| STT | Deepgram (default) or Google. |

### Note on the earlier SayItOnce vendor notes
The old `vendor-notes.md` (removed from this repo) listed `call.start`, `call.reconnect`, `call.end`, `ws.disconnect` and a `clear` message. These were not found in the current docs, which use `setup` (with `connectionType`) instead.

## 3. Character transitions (the core risk for this project)

`product-spec.md` proposes Redirect (A) and `<Dial><Application>` (B). Two simpler options come from the docs:

| Option | How | Status |
|---|---|---|
| **C: one session, voice switch** | Keep one WebSocket session. On a transition, send a `config` message to change `voice`, switch the system prompt on the server, and send a `play` clip as the connection sound. | Docs confirm mid-call voice change. Whether it sounds clean, and whether a clip plays reliably, is Unverified. |
| **D: end session, action URL returns next TwiML** | Server sends `end` with handoff data. Twilio calls the `<Connect action>` URL. The server returns TwiML starting the next `<Connect><ConversationRelay>` with a different voice and parameters. | Action callback is Confirmed. That its response TwiML continues the call is standard Twilio behavior but Unverified here. |
| A: REST redirect | Update the live call with new TwiML. | As in `product-spec.md`. |
| B: `<Dial><Application>` | Child call leg per character. | As in `product-spec.md`. Most complex. |

Recommended order to test: C, then D, then A. B only if all fail.

## 4. Other Twilio pieces

| Topic | Finding | Status |
|---|---|---|
| Browser calling | Voice JavaScript SDK client calls a TwiML App that returns CR TwiML. Cheaper than phone calls, and judges can use the same page. Caller `From` appears as `client:<identity>`. Needs an API key and TwiML App SID. | Confirmed |
| Outbound calls (stretch: the Passenger calls back) | Calls REST resource with a `from` number and a `url` returning CR TwiML. | Secondary. Verify in a spike. |
| SMS (optional) | US long-code SMS requires A2P 10DLC campaign registration, which can take days. | Confirmed (blocking), Secondary (timing). Not required for the core design. |

## 5. Cost planning

| Item | Figure | Status |
|---|---|---|
| Conversation Relay | $0.07 per active minute, voice billed separately | Confirmed |
| Inbound local voice | about $0.0085 per minute (US) | Secondary |
| Outbound voice | about $0.014 per minute (US) | Secondary |
| Local number | about $1.15 per month (US) | Secondary |

Planning estimate: about $0.08 to $0.09 per call minute. A full playthrough is perhaps 6 to 10 minutes, so about $0.50 to $0.90 each. $25 buys roughly 30 to 50 full playthroughs, including all testing and judging. Do prompt work in text, not on calls. Verify rates for your country.

## 6. Open questions

1. Which country is the Twilio number in? (Affects pricing, SMS, geo permissions.)
2. Is a browser-only link acceptable as the judge access method? (Ask the hackathon manager.)
3. Does a `config` voice switch sound clean enough for four distinct characters?
4. Does the `<Connect action>` response continue the call into a new CR session?
5. Does the AWS Mantle endpoint support streaming and structured output? (Model ID is needed only when writing the LLM adapter.)
6. Is ElevenLabs billed inside the $0.07 Conversation Relay minute?

## 7. Sources
- https://twilio.devpost.com/ , /rules , /resources
- https://www.twilio.com/docs/voice/twiml/connect/conversationrelay
- https://www.twilio.com/docs/voice/conversationrelay/websocket-messages
- https://www.twilio.com/docs/voice/conversationrelay/dynamic-configuration
- https://www.twilio.com/docs/voice/conversationrelay/turn-detection
- https://www.twilio.com/docs/voice/conversationrelay/best-practices
- https://www.twilio.com/docs/voice/conversationrelay/voice-configuration
- https://www.twilio.com/docs/voice/conversationrelay/onboarding
- https://www.twilio.com/en-us/products/conversational-ai/pricing
- https://www.twilio.com/en-us/blog/developers/tutorials/product/voice-ai-conversationrelay-twilio-voice-sdk
