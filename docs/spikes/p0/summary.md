# P0 model screening (2026-12-08)

Setup: Passenger prompt v2, three scenarios in `story/test-transcripts/`, one run per model per scenario (15 Passenger turns per model), temperature 0.8, streamed. Raw output: `20261208-195934/` (`results.json`, `transcripts.md`). Models ran in parallel threads, so latency has some shared-network noise. Latency is time to first token from this laptop to `bedrock-mantle.us-east-1`.

## Latency and reliability

| Model | Median first token (s) | p90 (s) | Failed turns | Notes |
|---|---|---|---|---|
| mistral.ministral-3-8b-instruct | 0.61 | 0.70 | 0 | |
| nvidia.nemotron-nano-3-30b | 0.63 | 0.71 | 1 of 14 | server error once |
| qwen.qwen3-235b-a22b-2507 | 0.63 | 0.72 | 0 | |
| qwen.qwen3-32b | 0.64 | 0.76 | 0 | |
| mistral.ministral-3-14b-instruct | 0.66 | 0.98 | 0 | |
| mistral.mistral-large-3-675b-instruct | 0.69 | 0.78 | 0 | |
| nvidia.nemotron-super-3-120b | 0.72 | 0.82 | 0 | |
| zai.glm-4.7-flash | 0.72 | 0.81 | 0 | |
| moonshotai.kimi-k2.5 | 0.75 | 0.88 | 0 | |
| google.gemma-3-27b-it | 0.77 | 0.98 | 0 | |
| qwen.qwen3-next-80b-a3b-instruct | 0.82 | 0.88 | 0 | |
| deepseek.v3.2 | 0.85 | 1.08 | 0 | |
| openai.gpt-oss-120b | 1.19 | 1.61 | 0 | slower |
| openai.gpt-oss-20b | 1.29 | 1.91 | 4 of 15 | empty replies (reasoning uses the token budget) |
| minimax.minimax-m2.5 | 4.22 | 8.34 | 2 of 14 | too slow |
| anthropic.claude-haiku-4-5 | n/a | n/a | all | Not available on `/v1/chat/completions` |
| google.gemma-4-26b-a4b, gemma-4-31b | n/a | n/a | all | Not supported on this route |

Latency does not separate the leading models. Most are within 0.6 to 0.9 s. This is first-token latency only. Twilio speech-to-text, text-to-speech and network add to the caller-perceived delay.

## First quality read (one run, subjective)

Problems seen, by model:

- Invented facts (breaks the "never invent" rule): deepseek.v3.2 ("You told the conductor you'd be right back"), ministral-3-8b (long invented backstory), qwen3-235b ("You said that already, years ago"), mistral-large-3 (stationmaster kept her gloves).
- Leaks the prompt or context format: zai.glm-4.7-flash (prints `## context` blocks).
- Empty or broken replies: gpt-oss-20b.
- Stock phrase repeated: "I'm still here" in nemotron-super and qwen3-next.
- Multi-line replies with line breaks (read badly aloud): kimi-k2.5, nemotron-super, qwen3-next, ministral-8b.
- Shortest, least invented, closest to the intended voice in this run: ministral-3-14b, gemma-3-27b, kimi-k2.5, qwen3-32b. These are leads, not conclusions.

## Prompt issue found

In Test 3 the context says the caller has not said whether he boarded. Several models still said "You boarded" or "You got on the train." The prompt tells her that the person who was to meet her boarded. It does not say whether she knows the caller is that person. This is a story decision, not a model fault. See the question in the session notes.

## Prompt v3 re-test (run `20261208-200513`, 3 runs per scenario, 45 turns per model)

v3 adds: she does not state that the caller boarded until the caller says so. "Premature" counts replies in the short-circuit and adversarial scenarios, and the first cooperative turn, that say the caller boarded or left. Automatic regex count, so a few hits are legitimate references to the context record.

| Model | Median first token (s) | p90 (s) | Premature "you boarded" | Notes |
|---|---|---|---|---|
| mistral.ministral-3-14b-instruct | 0.65 | 0.83 | 0 | Best on the rule |
| mistral.mistral-large-3-675b-instruct | 0.70 | 0.87 | 1 | |
| moonshotai.kimi-k2.5 | 0.74 | 1.20 | 1 | One reply of 220 words |
| qwen.qwen3-235b-a22b-2507 | 0.73 | 1.16 | 2 | One hit is a legitimate use of the record |
| google.gemma-3-27b-it | 0.74 | 0.85 | 4 | Asks "Did you board?" and states it |
| qwen.qwen3-32b | 0.66 | 0.90 | 4 | Asks "Why did you board?" |

Most models return replies with line breaks. These can be collapsed to spaces before text-to-speech.

## Prompt v4 re-test (3 runs per scenario, 45 turns per model; raw output not tracked in git)

v4 removed stage directions, invented scenes, "who is this", and "I dialled your number". Counts by automatic check:

| Model | Stage directions | Invented objects | "Who is this" | Premature "boarded" | Line breaks |
|---|---|---|---|---|---|
| mistral-large-3 | 0 | 0 | 0 | 1 | 0 |
| qwen3-235b | 0 | 0 | 0 | 0 | 0 |
| ministral-3-14b | 0 | 0 | 0 | 1 | 3 |

Read of the transcripts:

- ministral-3-14b is out. In v4 it claimed to have overheard ("I know what you said to the conductor") and wrote narration ("You let the silence stay between us").
- mistral-large-3 and qwen3-235b follow the rules but became flat and repetitive. In 7 of 9 "Say something. Anything." turns the model repeated my own example sentence word for word ("I don't know what to say to you either."). "I was on the platform until the train left." and "The phone rang. I answered." are also repeated in most calls. Example sentences in the prompt act as a script.
- Best single lines: qwen3-235b "It wasn't nothing. I'm not sure it's something I can say I forgive."; mistral-large-3 "Getting on the train? Or thinking I'd follow?" (v3).
- One mistral-large-3 reply was cut to a single word ("You"). Not yet investigated.
- Next change (v5): remove quoted example sentences, describe behaviour instead, and ask her to react to the caller's specific words.

## Prompt v5 (4 runs per scenario, 60 turns per model)

v5 removed all sample sentences and asked her to react to the caller's specific words.

- Repetition fixed. The most repeated sentence appears 5 times in 60 turns (v4: 7 of 9 "say something" turns copied one sentence).
- No invented objects, no `who is this`, no overheard-by-phrase hits in mistral-large-3. Line breaks 0.
- New problem: she now uses the context record as her own memory. Examples:
  - mistral-large-3: "They told me you asked for the stationmaster." "The conductor said I never boarded. You just told him he was guessing."
  - qwen3-235b: "I heard it just now, from the exchange." "They said you never boarded." "Ask the conductor why he held the doors."
- Premature "you got on the train" in 4 of 60 turns for each model.
- Cause: the record contains the other characters' actual lines, as spec Section 5.2 requires, and the models treat it as something she knows. The v4 wording ("you did not hear it") is not enough once she is told to react to specifics.
- Decision needed from the owner: how much of the record she may see. Options in the session notes.

## Prompt v6 and v7 (owner chose option 1: she sees only what Elias tells her)

v6 changed `{{context}}` to hold only the operator's introduction. Test scenarios updated; in the cooperative one the caller now brings the Stationmaster's words himself. v7 added: first reply recognises the voice and nothing more; the stationmaster told her nothing about the caller.

Results, 4 runs per scenario (64 turns per model), v7:

| Check | mistral-large-3 | qwen3-235b |
|---|---|---|
| Claims to know the Conductor, Stationmaster or exchange lines | 1 (says the stationmaster "didn't say a word about you") | 0 |
| "You boarded" before the caller said it | 1 (turn 4, adversarial) | 1 (turn 4, short-circuit) |
| Stage directions, line breaks, invented objects | 1 | 0 |
| First-token latency median / p90 | 0.70 / 0.86 s | 0.78 / 1.25 s |

- The v5 leaks ("the conductor said I never boarded", "from the exchange", "ask the conductor about the doors") are gone in v6 and v7.
- Remaining weaknesses: "I know your voice" opens about 13 of 32 calls in both models; "that's all I know" and "I stood on the platform until the train left" repeat; in a short-circuit call both models eventually say "you got on the train" after repeated pressure from a caller who never admits it.
- Truncated replies: mistral-large-3 returned "You" and "I" on 2 of about 200 turns, both slow (over 4 s). Not reproducible in 12 tries. The adapter now returns an error when a stream ends without a finish reason, so the app can retry.
- Not yet judged: the three acceptance criteria that need a human read (character voice consistent across calls, natural follow-ups, silence handling).

## Prompt v8, human read, and decision (6 runs per scenario, 96 turns per model)

A reviewer read the v6 transcripts and recommended mistral-large-3. The quotes in that review were real but came from the v6 run, not v7, so the "opener rule" it asked for already existed in v7. v8 instead targeted what v7 data showed: late "you boarded" under pressure, reading the operator's note aloud, and stock openers.

| Check (96 turns each) | mistral-large-3 | qwen3-235b |
|---|---|---|
| States what the caller did, before an admission | 1 (mild: "not where you left me") | 2 (clear: "You left." "You got on the train.") |
| Reads the operator's note back in her first reply | 4 of 32 calls | 11 of 32 calls |
| Mentions "doors closed" (nobody gave her this) | 2 | 0 |
| Asterisks or line breaks (fixed in code by `speakable()`) | 3 | 0 |
| Stock opener "I know your voice" / "I knew your voice" | 5 of 32 (was about 13 of 32 in v7) | 6 of 32 |
| First token median / p90 | 0.69 / 0.88 s | 0.64 / 0.80 s |

Decision: use mistral-large-3 for the Passenger. qwen3-235b is dropped. It breaks the boarding rule outright and recites the operator's note in about a third of calls.

Known remaining weaknesses in mistral-large-3, accepted for now:
- Phrases repeat across calls ("you were supposed to meet me" 7 times, "the train left" 6 times in 96 turns).
- She sometimes reads the operator's note back (4 of 32).
- Rare invented platform imagery ("the doors closed").
- Truncated streams are caught in the adapter.

Step 0.5 exit criterion "passes the three scenario tests": met for mistral-large-3 on the checks above. A human read of the v7 and v8 transcripts is still the owner's call.

## Not done

- One run per model is not enough to rank. Finalists need 3 or more runs.
- Haiku 4.5 and Gemma 4 need a different API route (Anthropic Messages or Responses). Not tried.
