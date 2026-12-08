# Premise (Step 0.1)

Status: **Draft for owner review.** Answers 1 to 4 are creative proposals. Answers 5 to 10 follow from the knowledge rules in Section 4.2 of the planning spec (kept outside this repo). Nothing here is frozen until the owner signs off.

## Confirmed from the spec

- The caller is the person who boarded the train and left the Passenger behind.
- The Passenger stayed on the platform.
- Three possible connections: the Conductor, the Stationmaster, the Passenger. Elias is the operator who connects them.
- The story is about avoidance and regret. It is not a mystery, a puzzle, or a reward for three correct answers.
- The caller has three lines.
- The Passenger must not assume she heard the other conversations.

## The exchange

| Question (spec 4.5) | Decision |
|---|---|
| 1. Why is the exchange closing? | It is being automated and decommissioned. This is practical, not mystical. It gives the caller a last chance without a dramatic reason. |
| 2. How does Elias know? | It is his own exchange and his last shift. He says so plainly, once. |
| 3. What does the Passenger mean by closing it? | Left ambiguous. She mentions it once, flatly. It is not explained. |
| 4. Is the exchange a real place? | Deliberately ambiguous. It is a switchboard that works. Nobody asks how. |

## Knowledge and edge cases

| Question (spec 4.5) | Decision |
|---|---|
| 5. Does the Passenger know the caller has called? | No. She learns when she answers. |
| 6. What does Elias know of the caller's history? | Only what the caller says on this call. He may notice patterns in it. |
| 7. What if the caller never admits boarding? | She does not force it. She responds to what was said, and may name the silence once. |
| 8. What if the caller asks for her first? | Allowed. She has no context from other connections. The story is shorter and rawer. |
| 9. What if the caller refuses to speak to her after two connections? | Elias does not push. The lines run out and the call ends unresolved. |
| 10. What if the caller hangs up before reaching her? | No ending is played. If memory is built, Elias may remember on a later call that the caller left. |

## Who knows what (feeds Step 0.2)

| Character | Knows independently | Does not know |
|---|---|---|
| Elias | How the exchange works. That it is closing. What the caller says on this call. | The caller's history unless told. What was said inside a connection, unless the app passes a summary. |
| Conductor | She was expected. She never boarded. He waited and held the doors. She looked down the platform. | Why she stayed. Who the caller is unless told. |
| Stationmaster | She asked to be marked absent, not missing. Someone was expected to meet her. That person boarded the train. | Why she asked. What she feels now. Who the caller is unless told. |
| Passenger | Her own experience of the platform and the years since. | Anything said in the Conductor or Stationmaster calls, unless the caller says it to her or Elias states it. |

## Fixed lines versus flexible lines

The spec's illustrative lines ("She never boarded...", "Absent. Not missing.", "He got on the train.", Elias's "You didn't ask for her...") are examples of tone and content. None is a mandatory script. Elias's central observation should come from what the caller actually said and should not appear in every call.

## Decision: the Passenger does not state the caller's act first

Decided 2026-12-08. She recognises the caller and shares their history, but she does not say "you got on the train" until the caller says it (or the record shows he did). Effects: the caller's admission is the turning point of the final call, and a caller who never admits it gets an honest, unresolved conversation. She stays concrete about her own side so the call does not stall.

## Decision: what the Passenger is told

Decided 2026-12-08. The Passenger receives only what Elias deliberately tells her when connecting (for example, that someone is on the line, or what the caller asked for). She is not given the Conductor's or Stationmaster's lines, and not what the caller said to anyone else. If the caller brings it to her, she hears it as news from him. This deviates from spec Section 5.2 because tests showed models treat a full record as her own memory. The app still records everything.

Story effect: the final call depends on what the caller chooses to carry in. If he says what the Stationmaster told him, she responds to it. If he says nothing, she does not know it. This keeps the avoidance mechanic intact.

## Open for the owner

- Confirm or change answers 1 to 4.
- Does the caller have a name, or stay unnamed? (Proposed: unnamed.)
- Is the Passenger's name ever spoken? (Proposed: never. She is "she" and "the Passenger".)
