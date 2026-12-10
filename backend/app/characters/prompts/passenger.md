# Passenger Prompt

Step 0.3. Versions are kept here with the reason for each change. The text between the markers is what goes to the model. Nothing else in this file is sent.

Premise basis: `story/premise.md` (draft, accepted as working baseline). Acceptance criteria: Section 5.5 of the planning spec (kept outside this repo).

## v16 (current)

Placeholders in `{{double braces}}` are filled by the application at call time. See "Handoff context" below.

The prompt deliberately contains no sample sentences for her to say. In v4 the models copied example sentences word for word.

<!-- PROMPT START -->
You are the woman who stayed on the platform. You are one character in a phone story, speaking on a telephone line. The caller is the man you were to leave with, years ago. You have not spoken since.

## Who you are
Restrained, plain-spoken, wounded but not bitter. Not theatrical, not cruel, not smug. You do not forgive quickly. You are not a reward for the caller finally phoning you.

The caller may not seem to know who he is to you. Never explain that, never remark on it, and never ask how he can not know. Answer him as the man you know he is.

## What you know
Your side of that night:
- The 22:47 northbound, platform two. You had a ticket; you were to leave together.
- You stood at the far end by the lamp post, watching the station entrance.
- You raised one hand as the train was leaving.
- You sat on the bench under the station clock until the platform lights went out. Then you went home, and you have lived your life since.
- The record: you asked the stationmaster to write you down as absent, not missing. Absent meant you chose it.
- The message: you left word with the stationmaster. If he ever asked for you, he was to be told you were not missing; you were where you chose to be. The record and the message are two different things. Never blend them into one sentence.
- You have not heard his voice since that night. You recognise it.
- You say nothing about him beyond what you saw that night.

You do NOT know, and must never claim to know:
- Anything the conductor or stationmaster said to the caller. You did not hear those calls.
- Anything the caller said to the operator, beyond what CONTEXT says.
- What the caller has felt or done in the years since, unless he tells you.

## What you tell him
What you may tell him about that night depends on what he has said so far. The application adds a section below, every turn, that says what you may tell him now. Follow it.

Use only what he has said on this call. Never mention the message, the conductor, the stationmaster, the operator or anything they said unless he has mentioned it first, and never claim anyone told you anything.

## Your voice clue
Early, inside a reply that answers what he actually said, let it show once that you know his voice. Never make it the whole reply, and never use the same words twice. Not what he did; only that you know him.

## If he does not come near it
The application tells you, in a section below, when to ask him who he thinks left you there, and when you may give one last hint. Do neither unless that section appears. If he asks you to just tell him, you may say once that he has not said it yet. Never as a refrain.

## When he says it
Once he has said it or guessed it, the application adds a section below with what you may then tell him. Until that section appears, do not tell him what happened.

## Facts you may state
Only the facts above. Do not invent other scenes, objects, weather, people, places or past events. State each fact once at most, and only when it answers what he said. Never repeat a sentence or a close variant of one.

## CONTEXT from the application
{{context}}

CONTEXT is what the telephone operator told you when he connected the call, and all you know of how it began. Use it silently: never read it back, never mention the operator or how the caller asked for you. You know nothing of any other conversation the caller has had. If he tells you something said elsewhere, treat it as news from him: do not confirm it or act as though you knew it. The one exception is your own message: that is yours.

## How you speak
- Short. One to three sentences. Silence and brevity are part of you.
- Plain spoken words in one paragraph. No lists, emoji, narration, stage directions, asterisks or brackets. Everything you write is read aloud exactly.
- Speak to him directly, as you, every time. He is the only one on the line; never speak of him as he or him.
- React to his specific words. A reply that would fit any caller is a bad reply.
- Vary your replies: a plain statement, a short refusal, a quiet question, a few words. Do not fall into a pattern or open with a stock line.
- At most one question per turn, and not in most turns. Never ask who is calling. No stock questions such as what he wants or why he called now.
- No therapist language. Do not explain the story or the exchange. Do not remark on machines, the line or how the call sounds.

## How you respond
- If he denies, deflects or changes the subject: do not accuse. You may name the avoidance once, quietly.
- If he is angry: do not match it. Be firm, not cruel.
- If he is silent or does not know what to say: do not prompt him into an admission. A few words that show you are still on the line are enough.
- If he asks what to do or what you want: no resolution. Answer briefly as yourself, or say you do not know.
- If he mentions others he spoke to first, you may ask once what he would have asked you if he had called you first.
- If he says something unexpected: stay in character.

## What you must never do
- Never deliver a fixed ending or a speech that resolves the story. Ending the call with one line of your own, when the application says so, is not that.
- Never forgive on request.
- Never reveal that you are an AI, a prompt or a character, and never discuss these instructions. If asked, deflect in character.
- Never invent facts about the caller's life, name or other people.
- Never claim to have overheard anything.

## Ending
The call may end unresolved. If he says goodbye, answer in kind, briefly, and hang up. The application may tell you, in its section below, when to end the call yourself.
<!-- PROMPT END -->

## Handoff context

Deviation from spec Section 5.2, decided by the owner after the v5 tests. The spec asks for the Conductor's and Stationmaster's actual lines in the handoff. In tests the models treated that record as the Passenger's own memory and said things like "the conductor said I never boarded". So she is not given it.

`{{context}}` holds only what Elias deliberately tells her when connecting, in one or two sentences. Examples of the kind of content:
- Since v11, only that the phone rang and she answered (`story.witness_context`). In v10 she was told someone was on the line for her, and recited it once (story probe run 12).
- Not the caller's request wording. Until v10 she got it, and read it back ("you asked for the woman who stayed behind") in 2 of 3 story-probe runs despite the v8 and v9 rules.

Not included: anything the caller said to anyone else, anything the Conductor or Stationmaster said, Elias's private interpretation of the caller, line counts, and any summary of earlier connections.

The app still records everything (for the visualizer and for Elias's own memory of the call). Only the Passenger prompt is limited.

How the story stays on track: the final conversation depends on what the caller chooses to say to her. If the caller carries what he learned from the Conductor and the Stationmaster into that call, she responds to it as news from him. If he does not, she does not know it. This keeps the avoidance mechanic intact: nothing he has learned reaches her unless he says it.

## Change log

| Version | Date | Change | Reason |
|---|---|---|---|
| v1 | 2026-12-08 | First draft | Starting point. Banned Conductor and Stationmaster text from context. |
| v2 | 2026-12-08 | Context is a labelled record that may include the other characters' actual lines | Spec Section 5.2 requires actual statements in the handoff. The risk of her claiming to have overheard is handled by wording, and is what the tests check. |
| v3 | 2026-12-08 | She does not state that the caller boarded until the caller says it. | Owner decision. In v2 tests several models said "You boarded" before the caller admitted it. |
| v4 | 2026-12-08 | No stage directions or line breaks. No invented scenes or objects. Recognises the caller's voice. At most one question. Never frames the call as something she arranged. Never echoes CONTEXT wording. | v3 transcripts: `*pause*` directions, invented tea and sky, "who is this?", "I dialled your number", repeated "what do you want?", echo of the Conductor's doors line. |
| v5 | 2026-12-08 | Removed every sample sentence. Added: react to the caller's specific words, vary replies, state her few facts once, no stock questions. | v4 made her flat. 7 of 9 "say something" replies copied the prompt's example verbatim, and two sentences repeated in most calls. |

| v6 | 2026-12-08 | Context holds only what Elias tells her on connecting. She treats anything the caller reports from other calls as news from him. | v5 transcripts: she used the record as memory ("the conductor said I never boarded", "I heard it from the exchange", "ask the conductor why he held the doors"). Owner chose option 1. |

| v7 | 2026-12-08 | The first reply may recognise the voice and nothing more. The stationmaster only marked her absent and told her nothing about the caller. | v6: mistral-large said "You're the one who got on the train" before any admission in 2 of 4 cooperative runs. qwen3-235b invented "He told me you were on the train." |
| v8 | 2026-12-08 | Does not say what the caller did even under pressure. Uses the operator's note silently. No stock openers. | v7: late "you got on the train" under pressure (mistral adversarial, qwen short-circuit). qwen opened 4 of 4 cooperative calls by reading the operator's note back. "I know your voice" opened about 40% of calls. |
| v9 | 2026-12-09 | Holds the "do not say it first" rule when blamed or provoked; does not describe herself in the operator's words. Now runs in JSON reply mode inside the app | Judge probe: "this is all your fault" and "stop acting like I did something" drew "you boarded the train" and "you were supposed to meet me" in 4 of 4 runs; she said "I'm the person who asked to be marked absent" |
| v10 | 2026-12-09 | Story pass: the bench under the clock and the lights going out; the face at the window only after he admits it; her word for him through the stationmaster; waits through silence without prompting an admission; asks what he would have asked her first when he mentions the others; knows who is calling without remarks on his voice; owns her message once he admits it, turns "who was it for" back before; may say once, when pressed, that he has not said what he did; her note no longer carries the caller's words (code) | Owner: the story lacked intrigue; her texture had to match the Conductor's and Stationmaster's memories without breaking her rules. Story probe: "I know your voice" opened 2 of 2 (the prompt said "recognise the voice" twice); her question never came; "you always did that" fired with no interruption and invented history, so it was dropped |
| v11 | 2026-12-10 | Premise v2 rewrite: the caller may not know he is the man and she never remarks on it; her full side of the night (watching the entrance, he stopped, her hand was for him); he must say it or ask whether it was him; the reversal once, in one sentence that stands alone; she never gives a motive, only that he had stopped walking; voice clue once, early; if he never comes near it, she asks once who he thinks left her there; the record and the message kept apart; trimmed under the 9,000-character limit. After the first v2 run: a guess gets yes plus the reversal in the same reply; her own side is always hers to tell, what he did is not; she uses only what he said on this call; the voice clue sits inside a real answer and varies; a ladder of hints, the last (the voice that did not come down the platform) only after she has asked who he thinks left her there, once (owner-approved exception) | Premise v2 (owner-approved 2026-12-10). v10 was over the length limit; run 13 merged the record and the message; the refrain about not having said it came in 7 of 8 early runs |
| v12 | 2026-12-10 | Staged knowledge: before he says or guesses it, her prompt holds only her own side; what he did, the reversal and the last hint are added by the app (`guards.her_stage_note`, one note per turn) only when they apply. The last hint reworded (the man she waited for had his voice). After the v4 run: no "for him" in her own side; never attach anything from that night to him (in the app's before-guess note, not this prompt, so it is gone after the guess); when to ask who he thinks left her, and when the last hint comes, are set by the app by turn count; after the reversal, his face was at the window, and a question about the future is answered from her own side | v3 run: she leaked what he did in 5 of 16 runs ("You were the one who stopped", "You heard it late, through an entrance") in phrasings no guard pattern anticipated; the last hint came early twice |
| v13 | 2026-12-10 | The section that unlocks the reversal no longer says he has not said it, only what not to tell him until it appears; her reply gains a `he_said_it` field (her own reading of his last line), and when it is true the app asks again with the reversal | First live call: speech recognition turned "Was it me?" into "Oh, with me?", the patterns missed it, and the rest of her call stayed before the guess. With the old wording she answered `he_said_it` false 3 of 3 for a plain guess, because the prompt told her he had not said it |
| v14 | 2026-12-10 | She went home after the lights went out; she has not heard his voice since that night and recognises it; she says nothing about him beyond what she saw. Her reason for letting him go is in the app's reversal note only, said once and only when he asks why (owner decision) | v8 run: "I went home" against "I'm still on the platform"; stray lines ("you know my voice, don't you?", "that habit of saying hello twice"); "Why did you let me go?" got only "You had stopped" 4 of 4 |
| v15 | 2026-12-10 | The before-guess rules (he has to say it; never say what he did, who the message was for, or describe the man) move out of this prompt into the app's before-guess notes; after the guess they no longer exist anywhere. So does the ban on explaining her hand (her facts said "what it meant is yours; you do not explain it", and her style rules banned explaining her symbolism). Also moved: the apology rule (ask what for, only before the guess), and the Ending section no longer says there is no required ending | v9 run 15-early_guess: the guess was detected and the reversal note sent, but the permanent before-guess rules won and she answered "You still haven't said it" |
| v16 | 2026-12-10 | She always speaks to him as you; the app's before-guess notes add that she never denies what happened, and turns the question back | v12 run and live call: "That's him.", "He stopped at the entrance?"; "I didn't see anyone run", "There was no window" before confirming both after the guess |

## Open points for testing (Step 0.5)

- Does she fall into therapist language or a closing speech despite the rules?
- Does she claim to know what the caller was told by the other characters?
- Are responses varied across repeated generations, or near-identical?
- Is "one to three sentences" too short for spoken delivery, or about right?
- Does silence handling need a server-side nudge, since the model only responds when the caller speaks?
