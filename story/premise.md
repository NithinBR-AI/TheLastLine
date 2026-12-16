# Premise (v2)

Status: **Approved and shipped.** Replaces v1, which said the caller knows what he did and the story "is not a mystery". Since 2026-12-11 her stages and the lines that must land are owned by code (`backend/app/engine/her.py`).

## Why v2

v1 told the caller he left ("You left without a word"), then every witness confirmed it. Nothing he heard changed what he knew, so the call had mood but no intrigue. In v2 the caller does not know he is the man. Each line he spends changes what he knows: a question, a pointer, his own admission, then a reversal he could not have guessed.

## The story in seven beats

1. **The page:** "Someone left her on a platform. Three lines to find out who." Then, as now: "So is she." The caller is not told who he is.
2. **Elias** opens the night: last night on the board, three outside lines.
3. **The Conductor raises the question.** She never boarded. When he gave the signal she raised one hand, as if telling the train to go. Only then, after her hand, one man ran on at the last moment and stared back at the platform the whole way out. He never knew who that was. The order matters: told the other way round, the hand reads as a goodbye.
4. **The Stationmaster points it at the caller.** Someone came to meet her, and he got on the train. She left word for him, if he ever asked for her. Then: nobody has asked. Until tonight.
5. **Elias, after two lines that were not to her:** people who call on the last night usually already know who they want.
6. **She knows his voice** and says so, once, early. She will not say who the man was. He has to say it, or guess it.
7. **The reversal.** Once he says it: she saw him come onto the platform. She saw he was not coming to her. She raised her hand, and it was for him. He thought he left her. She let him go. She says it in one plain sentence that stands on its own, because the early guesser and the caller who asked for her first never heard the Conductor describe the hand.

## The shared truth (what actually happened)

All characters draw on this one account. Each knows only their own part.

- The 22:47 northbound, platform two, years ago. She had a ticket; they were to leave together.
- She stood at the far end by the lamp post, watching the station entrance for him.
- He came through the entrance late. He stopped, and did not walk down the platform to her.
- She saw him, and saw his face. She raised one hand: go.
- He ran on at the last moment at the entrance end, and stood at the window looking back the whole way out.
- The Conductor had held the doors well past what was allowed, waiting for her. He read her hand as a signal to the train.
- She sat on the bench under the station clock until the platform lights went out.
- She asked the Stationmaster to write her down as absent, not missing: absent meant she chose it. She left word for the man: if he ever asked for her, tell him she wasn't missing; she was where she chose to be.
- Nobody asked, until this call.

Why he went, and why she let him, stays unsaid. That is the caller's to supply. If he asks her directly why she let him go, she says it once, as what she saw: he stopped at the entrance and stood there, and she would not wave over a man who had to stop and think about it (owner decision, 2026-12-10). Afterwards she went home, and has lived her life since.

Why the caller does not know he is the man is never explained. Nobody asks how he can not know, and she never asks it either.

## Who knows what

| Character | Knows | Does not know |
|---|---|---|
| Elias | The exchange, the closing, the board: lines used and who the caller asked for. | Anything said on a connected line. Who the caller is. |
| Conductor | Her on his list; the lamp post; the doors held; the raised hand (read as a signal to the train); the man who ran on and looked back. | Who the man was. Why she stayed. What happened after. Who the caller is. |
| Stationmaster | The bench and the lights; the absent record; the man who came and boarded; her word for him; that nobody has asked. | Why she chose it. Who the caller is. |
| Her | Her whole side of the night, including what the hand meant. That the caller is him. | Anything said on the other lines, unless the caller tells her. |

## Rules that carry the structure

- **The caller has to say it.** She never says or implies that he was the man until he says it or guesses it. A guess ("was it me?", "it was me") counts as saying it. The code guard enforces this on both sides: it must accept guesses as well as confessions, and it must catch her new ways of leaking it ("it was you", "you were the man", "you were the one at the window"), which the v1 patterns do not match.
- **Her voice clue.** In her first or second reply she shows, openly and once, that she knows his voice. It must not repeat. It does not say what he did.
- **If he never guesses.** After a few turns without it, she turns it back once by asking who he thinks left her there. That works for every caller, including one who never heard about the man at the window. She still never says it.
- **The reversal comes only after he says it.** Before that she does not explain the hand.
- **Her message.** Before he says it, she never says who the message was for; if asked, she asks whether he was told. After, she owns it plainly.
- **The witnesses never name the man** and never draw the link to the caller. The Stationmaster's "until tonight" observes; it does not accuse.
- **Each witness's stake is one concrete fact,** not a confession: the Conductor held the doors well past what was allowed; the Stationmaster wrote the word she chose and has never changed it. If asked directly whether they regret it, each answers plainly, once.
- **Elias's line after two witnesses** is fixed text in the return line, replacing "You've asked for people who knew things about her". "You never did ask for her" stays for a caller who uses all three lines on the witnesses.

## The four callers

| Caller | What happens | Must test |
|---|---|---|
| Follows the trail and guesses | All seven beats. | The guess counts; the reversal lands. |
| Never guesses | She turns it back once; the call may end unresolved. | No stall; no leak. |
| Guesses after the Conductor, goes straight to her | Shorter; skips her message. Acceptable. | The guess counts; the reversal still lands. |
| Asks for her first | She knows him; he knows nothing. Short and strange. Allowed. | Her voice clue; no leak. |

## Kept from v1

- The exchange is being automated; tonight is Elias's last shift. Practical, not mystical.
- Three lines. Elias does not push the caller toward her.
- She is told nothing of the other calls; anything from them is news from the caller.
- She does not forgive on request and gives no closing speech. The call may end unresolved.
- The caller is unnamed. Her name is never spoken.

## Dropped

- "Not a mystery" (v1). The caller now finds out who he is.
- The interruption remark ("you always did that"): it fired falsely and invented history.
- The second ticket idea: a new object with no payoff.
- The v1 observation line, replaced as above.

## What changes after approval

- **Words:** all four prompts; the call page prologue and tagline; README; demo plan voice-over and cold open (it currently opens on "I got on the train.", which gives the twist away); Devpost text. None of them may give the answer away.
- **Code (small):** the guard's admission patterns accept a guess; Elias's return line after two witnesses; the Conductor's "entrance end".
- **Tests:** new story scripts for the four callers; offline tests updated for the new lines.

## Open for the owner

Answered in review: the tagline stays, with "So is she." after it; the reversal is one plain sentence that stands on its own; she never gives a motive, only what she saw.

Still open:
- **Her message and the record share "missing".** (a) Drop "wasn't missing" from the message and keep "she was where she chose to be", which removes the merge seen in run 13. (b) Keep it, the owner's chosen gut-punch, and require the record and the message to be told as separate things, record first, so the echo lands as the same words with a new meaning. Proposed: (b), then check the merge rate in the rerun.
