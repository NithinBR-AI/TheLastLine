Below is the working project specification for The Last Line. It captures the idea, the current story, the intended judge experience, the Twilio architecture, and a step-by-step development plan.

I've deliberately separated decisions we've made from things that still need investigation. In particular, the Passenger's prompt, the exact transfer lifecycle, voice availability, and the final exchange-closing explanation are not treated as settled facts.

This is a foundation document for the developer. It is detailed enough to understand and begin the work, but it does not pretend that untested technical decisions are already proven.

# THE LAST LINE
## Product, Story, Demo & Technical Implementation Specification

**Project:** The Last Line
**Elevator Pitch:** A caller gets three chances to reach the woman he left behind. An old switchboard connects him to those who remember her—until he must finally speak to her himself.
**Category:** Twilio Voice AI Hackathon — Track 2: Voice-First NPC
**Document status:** Working project specification — investigation and implementation planning
**Version:** 0.1
**Date:** 8 December 2026

---

# 1. Product Overview

## 1.1 One-line description

**The Last Line is a voice-first interactive story in which a caller has three chances to reach someone they left behind, but must first describe that person to an old switchboard operator who interprets their words and connects them to the people who know her.**

## 1.2 Product concept

The user calls a real telephone number.

An operator named Elias answers. He explains that the exchange is closing and that only three outside lines remain.

The caller is trying to reach someone they have not spoken to in years.

However, instead of asking directly for that person, the caller describes her indirectly.

Elias interprets the description and connects the caller to a different character.

Each connection is a separate voice interaction with a distinct character:

- The Conductor.
- The Stationmaster.
- The Passenger.

Each connection consumes one of the three available lines.

The caller hears different perspectives on the same person. These perspectives gradually expose what happened on the railway platform and, more importantly, what the caller did.

The caller eventually has to speak to the person they were avoiding.

The experience is not primarily a mystery to solve. It is an emotional story about avoidance, regret, and the difficulty of speaking directly to someone after years of silence.

## 1.3 Core product principle

The phone call is the product.

The application must not feel like a conventional chatbot that happens to use a telephone.

The caller should experience:

1. A real telephone call.
2. A distinct operator answering.
3. A description being interpreted.
4. A connection to another voice.
5. A meaningful conversation.
6. A return to the operator.
7. A limited number of remaining connections.
8. A final conversation that depends on what the caller actually said.

Twilio must be central to the experience, not merely used to provide a phone number.

## 1.4 What makes the concept different

The central mechanic is not simply transferring a caller to another AI character.

It is **interpretation followed by connection**.

The caller describes a person. Elias interprets that description and decides which character the caller should reach.

The caller may think they are describing the Passenger, but their words can also reveal something about themselves.

The connections are therefore not arbitrary branches. They are different perspectives on the caller's relationship with the Passenger.

The mechanic should make the caller want to retry the experience and describe the person differently.

---

# 2. Product Goals and Non-Goals

## 2.1 Goals

The project must demonstrate:

- A real inbound telephone call using Twilio.
- Natural voice conversations using Twilio ConversationRelay.
- An operator character with a distinct personality.
- Multiple independently configured NPC experiences.
- Contextual interpretation of caller descriptions.
- Meaningful call transitions between characters.
- A limited three-line mechanic.
- Persistent conversation state across character transitions.
- Character-specific responses based on the actual conversation history.
- A compelling emotional ending.
- A working demonstration that judges can access.

## 2.2 Non-goals

The project is not intended to become:

- A general-purpose voice assistant.
- A multi-agent orchestration platform.
- A large interactive-fiction engine.
- A complex game with inventory, scores, or achievements.
- A real telephone directory or public switchboard.
- A conventional customer-support application.
- A large frontend application with user accounts.
- A custom speech recognition or speech synthesis platform.
- A system requiring LangGraph or elaborate agent frameworks.

The implementation should remain small and focused on the experience.

---

# 3. Core User Experience

## 3.1 Entry point

The user calls the published Twilio telephone number.

Elias answers.

The opening should establish:

- This is an old telephone exchange.
- The exchange is closing.
- Three outside lines remain.
- The caller must describe the person they want to reach.

Illustrative opening:

> "The exchange closes in two minutes. Three outside lines remain. Who are you calling for?"

The exact reason the exchange is closing is not yet finalised. The current story direction is that the Passenger is closing the exchange herself. This needs to be resolved in the final story design.

## 3.2 Main interaction loop

The core interaction is:

**Describe → Interpret → Connect → Converse → Return → Repeat**

The caller gives a natural-language description.

Elias interprets it and chooses a destination.

The caller is connected to the relevant NPC through a distinct voice session.

When the NPC conversation ends, the caller returns to Elias.

Elias updates the remaining-line count.

The caller can then try another description.

## 3.3 Three-line constraint

There are three outside lines.

Each completed character connection consumes one line.

The line count is maintained by the application, not by the LLM.

The model must never independently decide that a line has been refunded or that more lines are available.

The intended sequence is:

| Connection | Character | Narrative purpose |
|---|---|---|
| First | Conductor | Establish that the Passenger was expected but never boarded |
| Second | Stationmaster | Reveal that she asked to be marked absent, not missing |
| Third | Passenger | Bring the caller face-to-face with the person they left behind |

The system should not force this exact sequence if the caller behaves differently. However, the default experience should make this sequence possible and coherent.

### Important rule

A caller who asks for the Passenger immediately should not be artificially blocked by an arbitrary puzzle.

Elias may challenge the caller's description, but the experience must permit reasonable shortcuts.

A shortcut may produce a shorter, less revealing story. That is acceptable.

The application should not punish natural conversation merely to protect a predetermined script.

## 3.4 Connection cost

The line is consumed when the connection is successfully established according to the agreed connection-state definition.

The exact moment of consumption needs to be specified after testing the transfer lifecycle.

At minimum, distinguish:

- Connection requested.
- Connection attempt started.
- Character session established.
- Character conversation completed.
- Connection failed.

A failed connection must not silently consume a line.

Whether a successfully established but immediately abandoned connection consumes a line requires a product decision.

---

# 4. Story and Narrative Specification

## 4.1 Story premise

The caller is the person who boarded the train and left the Passenger behind.

The caller and Passenger have not spoken in years.

The caller has finally called the old exchange because it is closing.

But the caller cannot bring themselves to ask directly for the Passenger.

Instead, the caller describes her through other people and through events surrounding the railway platform.

The Conductor and Stationmaster become witnesses to the Passenger's experience.

They reveal things she said and did.

The caller hears things they might have known if they had contacted her instead of remaining silent.

The emotional centre of the story is not discovering why she disappeared.

It is recognising that the caller has spent years describing her through other people's perspectives rather than speaking to her directly.

## 4.2 The four characters

### Elias — The Operator

Role:
- Answers the call.
- Explains the exchange.
- Interprets caller descriptions.
- Chooses the destination.
- Maintains the line-count narration.
- Returns the caller to the exchange after each connection.

Personality:
- Calm.
- Precise.
- Economical with words.
- Observant.
- Not sentimental.
- Not a narrator who explains the story to the caller.

Elias should be able to recognise patterns in what the caller says.

He should not know the caller's private history unless the caller has revealed it.

He should not behave as if he already knows the entire story.

His most important narrative observation is:

> "You didn't ask for her. You asked for people who knew things about her."

This line should emerge naturally from the conversation and should not be delivered as a mandatory scripted line in every call.

### The Conductor

Role:
- First possible connection.
- Was expecting the Passenger.
- Knows she never boarded.
- Remembers waiting for her.

Personality:
- Tired.
- Observant.
- Restrained.
- Speaks from memory rather than dramatic exposition.

Narrative information:
- The Passenger was expected.
- She never boarded.
- The Conductor waited longer than he should have.
- She was looking down the platform.

Illustrative dialogue:

> "She never boarded. I was told she'd be there. I kept the doors open longer than I should have."

If asked why she did not board:

> "No. She just kept looking down the platform."

The Conductor must not explain the entire story or know the caller's identity unless the caller has provided it.

### The Stationmaster

Role:
- Second possible connection.
- Helped the Passenger remain behind.
- Knows she requested to be marked absent rather than missing.

Personality:
- Deliberate.
- Practical.
- Restrained.
- Slightly uncomfortable with his role in the situation.

Narrative information:
- The Passenger asked him to mark her absent.
- She did not want to be recorded as missing.
- Someone was expected to meet her.
- The person who was supposed to meet her boarded the train.

Illustrative dialogue:

> "She asked me to mark her absent. Not missing. Absent."

And:

> "Someone did. He got on the train."

The Stationmaster must not turn into an exposition device. He should answer the caller's actual questions.

### The Passenger

Role:
- Final and most important character.
- The person the caller left behind.
- Has her own agency and perspective.
- Has not simply waited passively for the caller to discover the truth.

Personality:
- Emotionally restrained.
- Familiar with the caller.
- Wounded but not theatrical.
- Not smug.
- Not a reward for completing the other conversations.
- Does not immediately forgive the caller.

The Passenger is the highest-risk character in the project.

Her responses must depend on what the caller actually said and did.

She must not simply deliver a fixed emotional ending.

She must not assume that she heard the Conductor's or Stationmaster's conversations.

She must distinguish between:
- What she independently knows from her own experience.
- What the caller has told her.
- What Elias has explicitly communicated.
- What the application has included in the handoff context.

The Passenger should not claim knowledge of conversations she did not hear.

## 4.3 Current narrative progression

The intended default story progression is:

### First connection — The Conductor

Caller:

> "The person who was supposed to be on the train."

Elias interprets the description.

The Conductor is a reasonable destination because he was expecting the Passenger.

The caller hears that she never boarded and that the Conductor waited for her.

The caller learns that she was looking down the platform.

### Second connection — The Stationmaster

Caller:

> "The person who helped her stay behind."

Elias connects the caller to the Stationmaster.

The Stationmaster explains that she asked to be marked absent, not missing.

The caller asks:

> "Someone was supposed to meet her?"

The Stationmaster responds:

> "Someone did. He got on the train."

This is the first direct implication of the caller's own action.

### Third connection — The Passenger

Caller:

> "I want the person who asked to be marked absent."

Elias recognises that the caller is finally asking for the Passenger.

Elias connects the caller.

The Passenger's response must use the actual conversation history.

Possible final exchange:

Caller:

> "I got on the train."

Passenger:

> "I know."

Caller:

> "I thought you'd come."

Passenger:

> "I was on the platform until it left."

Passenger:

> "What would you have asked me if you'd called me first?"

Caller:

> "I don't know. That's why I didn't call."

This is illustrative dialogue, not a fixed mandatory ending.

The final interaction must remain conversational and respond to the actual caller.

## 4.4 Narrative constraints

The story must not become:

- A mystery about a secret object.
- A detective investigation.
- A puzzle where the caller must discover a password.
- A sequence of characters repeating the same information.
- A scripted emotional reward after three correct answers.
- A story where the Passenger knows everything because the model has been given the full transcript.

The caller's emotional avoidance is the central narrative mechanic.

The three connections should expose different perspectives, not simply provide three pieces of a puzzle.

## 4.5 Open narrative decisions

These require further story analysis:

1. Why exactly is the exchange closing?
2. How does Elias know that it is closing?
3. What does the Passenger mean by closing the exchange?
4. Is the exchange a literal physical place, a metaphorical service, or a deliberately ambiguous story device?
5. Does the Passenger know the caller has called before she answers?
6. What information does Elias have about the caller's history?
7. How does the Passenger respond if the caller never admits boarding the train?
8. What happens if the caller reaches the Passenger first?
9. What happens if the caller refuses to speak to the Passenger after the first two connections?
10. What is the ending if the caller disconnects before reaching her?

These decisions must be resolved before the narrative prompts are frozen.

---

# 5. Passenger Prompt Validation

## 5.1 Why this comes first

The Passenger determines whether the story works.

If she gives the same response regardless of what the caller said, the central mechanic collapses.

The application would then be a routing game with a scripted ending rather than a responsive voice-first story.

The Passenger prompt must be validated before full application development.

## 5.2 Required context

Before connecting the caller to the Passenger, the application should assemble a structured handoff context.

It should include:

- The caller's actual descriptions.
- The caller's questions and significant statements.
- The Conductor's actual responses, if that connection occurred.
- The Stationmaster's actual responses, if that connection occurred.
- The order of connections.
- The number of lines used.
- The caller's explicit admissions.
- Any unresolved contradictions.
- What the Passenger is allowed to know independently.

Do not send only a generic summary such as:

"The caller has learned that the Passenger waited for him."

The context must preserve the actual statements that matter.

## 5.3 Knowledge boundaries

The Passenger must not be told that she heard the Conductor or Stationmaster.

The prompt must distinguish:

**Passenger's personal knowledge**
- What she experienced.
- What she remembers.
- What she knows about the caller from their shared past.

**Caller-provided information**
- What the caller has explicitly admitted.
- What the caller has asked.
- What the caller appears to believe.

**Elias-provided information**
- Only information deliberately conveyed to the Passenger.

**Application context**
- A factual record of earlier conversation events.
- Not automatically something the Passenger personally knows.

The prompt must instruct the model to use this context naturally without reciting a report.

## 5.4 Required test transcripts

Three transcripts must be created and tested.

### Test 1 — Cooperative caller

The caller follows the intended sequence:

1. Describes the person who was supposed to be on the train.
2. Speaks to the Conductor.
3. Asks about why she did not board.
4. Speaks to the Stationmaster.
5. Learns she asked to be marked absent.
6. Finally asks for the Passenger.
7. Admits that he boarded the train.

Expected result:
- Passenger responds to the caller's actual admission.
- She does not repeat the Conductor's or Stationmaster's lines.
- She does not sound like a narrator explaining the plot.
- The emotional tension is present without forced forgiveness.

### Test 2 — Short-circuit caller

The caller asks for the Passenger immediately.

Expected result:
- The caller is not blocked by arbitrary game logic.
- Elias can challenge the caller's wording if appropriate.
- If the caller reaches the Passenger, she has less context about what the caller has learned.
- The Passenger's conversation differs meaningfully from Test 1.
- The caller can still have a meaningful experience.

### Test 3 — Adversarial caller

The caller argues with Elias, rejects the Conductor interpretation, or gives deliberately ambiguous descriptions.

Expected result:
- Elias remains calm.
- The routing system does not randomly change destinations.
- The caller's actual words remain available to the application.
- The Passenger does not receive false assumptions.
- The story does not collapse if the caller refuses to follow the intended sequence.

## 5.5 Prompt acceptance criteria

The Passenger prompt is accepted only if:

- Responses differ meaningfully across all three transcripts.
- She never claims to have overheard another character.
- She recognises explicit admissions.
- She does not assume facts that the caller has not revealed.
- She can ask natural follow-up questions.
- She does not force the caller into the scripted final exchange.
- She can respond to silence, denial, anger, uncertainty, and regret.
- She remains recognisably the same character across different conversations.

The prompt should be tested repeatedly, not accepted after one good response.

---

# 6. Twilio and Technical Architecture

## 6.1 Architecture principle

Use Twilio for telephone connectivity, call control, speech recognition, and speech generation.

The application is responsible for:

- Character behaviour.
- Routing decisions.
- Story state.
- Line-count enforcement.
- Context construction.
- Conversation history.
- Returning the caller to Elias.

The implementation should use one backend application, one LLM integration, and a small amount of persistent state.

## 6.2 Proposed stack

| Layer | Proposed technology | Purpose |
|---|---|---|
| Telephony | Twilio Programmable Voice | Inbound telephone call and call control |
| Voice AI | Twilio ConversationRelay | Speech recognition, speech generation, WebSocket interaction |
| Backend | Python + FastAPI | Webhooks, WebSocket handlers, routing, session state |
| LLM | One selected LLM provider/model | Character dialogue and description interpretation |
| Database | PostgreSQL | Persistent call and story state |
| Frontend | React + TypeScript | Minimal live demo visualizer |
| Hosting | One always-on backend host | Webhooks and WebSocket endpoint |
| Frontend hosting | Vercel or equivalent | Visualizer |
| Sound | Hosted short audio asset | Optional exchange connection sound |

These are proposed implementation choices. Final hosting, model, and voice selections require validation.

## 6.3 Twilio components

### Programmable Voice

Responsibilities:
- Receive the incoming call.
- Execute TwiML.
- Control call flow.
- Start and end character connections.
- Return the caller to Elias.

### ConversationRelay

Responsibilities:
- Receive caller speech.
- Convert speech into text.
- Send conversation events to the backend over WebSocket.
- Receive text responses from the application.
- Generate speech for the caller.

The application should not build its own speech recognition or audio streaming pipeline.

### WebSocket

The backend receives ConversationRelay events.

Important event types to handle include:

- `setup`
- `prompt`
- `interrupt`
- `dtmf`, if enabled and needed
- Error events
- Session termination events

The application should stream generated text back to ConversationRelay where supported.

The exact event schema and message handling must be checked against the current Twilio documentation during implementation.

## 6.4 Proposed call-control strategy

Two approaches will be investigated.

### Approach A — Redirect (first implementation)

Use Twilio call control to change the active call's TwiML instructions.

Conceptually:

1. Caller is connected to Elias.
2. Elias selects a character.
3. Current ConversationRelay session ends.
4. The active call is redirected to the selected character's TwiML.
5. The character starts a new ConversationRelay session.
6. The character ends the interaction.
7. The call is redirected back to Elias.

Advantages:
- Simpler first implementation.
- Avoids parent/child call-leg management.
- Allows early validation of the game loop.
- Less transfer lifecycle complexity.

Risks:
- The exact transition between ConversationRelay sessions needs testing.
- The voice change may not feel like a discrete telephone connection.
- The caller may hear an awkward pause.
- Session and call-control timing must be handled correctly.

An optional short exchange sound can be played between characters if the transition needs an audible marker.

### Approach B — Dial/Application (upgrade candidate)

Use Twilio `<Dial><Application>` to connect the caller to a child call leg handled by a TwiML application.

Conceptually:

1. The parent call is connected to Elias.
2. Elias selects a character.
3. Twilio dials the character application as a child leg.
4. The child application starts the character's ConversationRelay session.
5. The character completes the interaction.
6. The child call ends.
7. The parent's Dial action callback runs.
8. The parent call resumes with Elias.

Advantages:
- A more distinct connection experience.
- A natural audible pause before the new character answers.
- Separate child call lifecycle.

Risks:
- Parent and child CallSid management.
- Child connection failures.
- Early termination behaviour.
- Correct sequencing of the ConversationRelay action callback and parent Dial action callback.
- Returning to Elias reliably.
- Potentially more complicated recovery.

This is not yet validated as a complete end-to-end flow.

### Implementation decision

Build Approach A first.

Only investigate Approach B after the basic game loop works.

If Approach B is unreliable or consumes disproportionate development time, retain Approach A and improve the transition with an intentional exchange sound.

Do not jeopardise a working submission for a marginal sensory improvement.

## 6.5 Character configuration

Use one backend character engine.

Do not create four separate applications or four independent agent frameworks.

Each character should have a configuration containing:

- Character ID.
- Character name.
- System prompt.
- Voice provider.
- Voice identifier.
- Speaking style.
- Knowledge boundaries.
- Allowed context.
- Conversation ending rules.

Illustrative configuration:

| Character | Voice identity | Behaviour |
|---|---|---|
| Elias | Controlled, clear | Interprets and routes |
| Conductor | Tired, reflective | Recalls waiting |
| Stationmaster | Deliberate, practical | Explains the absence record |
| Passenger | Restrained, personal | Responds to the caller's history |

The exact voice IDs must be selected after auditioning the available ConversationRelay voices.

The voices should be auditioned together to ensure they sound sufficiently different.

## 6.6 LLM architecture

Use one model integration initially.

The backend selects a character prompt and supplies the appropriate conversation context.

There is no requirement for four independent AI agents.

The LLM must not control authoritative application state.

For example:
- The LLM may recommend a destination.
- The backend validates the destination.
- The backend consumes the line.
- The backend decides which character session to start.

This separation is mandatory.

## 6.7 Description interpretation

Elias receives a natural-language description.

The application must identify the most appropriate destination.

A proposed structured result:

- `destination_character`
- `interpretation`
- `confidence`
- `reason`
- `clarification_required`

The final schema needs to be designed and tested.

The LLM must not invent a destination outside the permitted character set.

If the description is ambiguous, Elias may ask a natural clarification question.

If a description reasonably maps to multiple characters, the application should use the story's intended interpretation rules rather than random routing.

The routing system should not be a rigid keyword-matching exercise.

## 6.8 State management

The backend must maintain authoritative state for each parent call.

Suggested state fields:

- Parent CallSid.
- Current active character.
- Child CallSid, if using Dial/Application.
- ConversationRelay session ID.
- Number of lines available.
- Number of lines consumed.
- Connection history.
- Caller descriptions.
- Caller questions and statements.
- Character responses.
- Character-specific conversation history.
- Explicit admissions.
- Current story state.
- Call status.
- Last successful transition.
- Timestamps.

The actual database schema should be created after the Redirect prototype clarifies the required lifecycle.

Use PostgreSQL as the initial persistent store.

Do not introduce Redis unless an observed technical requirement justifies it.

## 6.9 Context handoff

The application must preserve context across character transitions.

Each character should receive only the context needed to respond naturally.

For example, the Passenger may receive:

- The caller's exact description.
- The caller's explicit admission.
- The caller's earlier questions.
- The relevant Conductor and Stationmaster statements.
- A structured distinction between what she knows and what the caller has learned.

The Passenger must not be told that she personally heard the earlier conversations.

Context should be generated by the application, not by asking one LLM character to write a potentially unreliable summary for another.

## 6.10 Security

Minimum requirements:

- Validate Twilio webhook signatures.
- Validate ConversationRelay WebSocket signatures according to Twilio's documented requirements.
- Keep Twilio credentials and LLM API keys in environment variables.
- Never expose credentials to the frontend.
- Do not log secrets.
- Avoid storing unnecessary personal information.
- Associate WebSocket sessions with the correct call.
- Reject invalid or unexpected character identifiers.
- Prevent duplicate state transitions from consuming multiple lines.
- Validate callback requests before changing authoritative state.

The exact signature-validation implementation must be verified against the current Twilio SDK and documentation.

---

# 7. Backend Application Components

The proposed backend should be a single FastAPI application with clearly separated modules.

## 7.1 Inbound call handler

Responsibilities:
- Receive Twilio inbound-call webhook.
- Create or retrieve the call session.
- Initialise state.
- Return TwiML connecting the caller to Elias.

## 7.2 ConversationRelay WebSocket handler

Responsibilities:
- Accept the Twilio WebSocket connection.
- Validate the request.
- Process setup and prompt events.
- Maintain the active character session.
- Call the LLM.
- Stream responses to ConversationRelay.
- Handle interruption and termination.
- Update the application state.

## 7.3 Character engine

Responsibilities:
- Load character configuration.
- Select the correct system prompt.
- Construct character context.
- Invoke the LLM.
- Validate generated responses.
- Apply character-specific conversation rules.

## 7.4 Routing engine

Responsibilities:
- Interpret caller descriptions.
- Select an allowed destination.
- Ask for clarification when necessary.
- Prevent invalid routes.
- Record the interpretation and selected destination.

## 7.5 Transfer controller

Responsibilities:
- End the current character session.
- Start the next character session.
- Handle Redirect first.
- Support Dial/Application if the upgrade is validated.
- Return the caller to Elias.
- Handle failures and duplicate callbacks.

## 7.6 Session manager

Responsibilities:
- Maintain the three-line count.
- Persist connection history.
- Store caller and NPC statements.
- Maintain current story state.
- Associate parent and child calls.
- Construct handoff context.

## 7.7 Visualizer event publisher

Responsibilities:
- Publish relevant call-state events to the frontend.
- Show active character.
- Show descriptions and completed connections.
- Update remaining lines.

The frontend must not be the source of truth for the game state.

---

# 8. Frontend Demo Visualizer

## 8.1 Purpose

The visualizer exists to help judges understand the voice interaction.

It is not a second product.

The phone call remains the primary experience.

## 8.2 Required visual elements

1. Project title: The Last Line.
2. Three outside-line indicators.
3. Current active character.
4. Caller descriptions.
5. Completed connections.
6. Current call status.

## 8.3 Visual behaviour

When Elias answers:
- Show Elias as active.
- Show three available lines.

When the caller describes someone:
- Display the actual caller description.

When a connection is established:
- Mark one line as consumed.
- Display the active character.

When the character ends:
- Show the completed connection.
- Return the active indicator to Elias.

When the Passenger answers:
- Display the Passenger as active.
- Show the previous connection history in a restrained manner.

## 8.4 Technical approach

Use a small React + TypeScript frontend.

Use server-sent events or another simple server-push mechanism if appropriate.

The frontend must reflect actual backend events.

Do not build:
- User authentication.
- A general admin dashboard.
- A character management interface.
- A game editor.
- Elaborate animations.

The first implementation can use a single page.

---

# 9. Error Handling and Recovery

The application must explicitly handle the following cases.

## 9.1 Caller hangs up

- Detect call termination.
- Mark the session as ended.
- Stop processing further responses.
- Avoid leaving active character sessions running.

## 9.2 LLM latency

- Avoid long unexplained silence.
- Use brief character-appropriate acknowledgement when appropriate.
- Stream responses where supported.
- Measure actual response latency.

## 9.3 Caller interrupts

- Handle ConversationRelay interruption events.
- Stop or cancel the previous generation where possible.
- Do not continue speaking over the caller.
- Preserve the latest valid caller input.

## 9.4 ConversationRelay disconnects

- Attempt the documented reconnection mechanism where configured.
- Restore session state using the relevant session identifier.
- Avoid duplicating completed turns.
- Provide a graceful fallback if recovery fails.

## 9.5 Character connection fails

- Do not silently consume a line.
- Record the failure.
- Return the caller to Elias if the call remains active.
- Provide a natural recovery message.

## 9.6 Duplicate callbacks

- Make state transitions idempotent.
- Ensure a callback cannot consume the same line twice.
- Record completed transition IDs or equivalent state.

## 9.7 Invalid destination

- Reject unknown character identifiers.
- Do not allow the LLM to create arbitrary destinations.
- Return the caller to Elias and request clarification.

---

# 10. Development Plan

Development should be staged so that the highest-risk questions are answered before significant implementation investment.

The following sequence is the proposed execution plan.

## Phase 0 — Investigation and decisions

**Objective:** Close the essential product and technical uncertainties.

### Step 0.1 — Freeze the current story premise
- Confirm caller is the person who boarded the train.
- Confirm Passenger was left on the platform.
- Confirm the three-character structure.
- Confirm that the story is about avoidance and regret, not a mystery.
- Resolve the exchange-closing explanation.

### Step 0.2 — Define the Passenger's knowledge
- Identify what she knows independently.
- Identify what she does not know.
- Define what Elias may communicate.
- Define what the application may pass as context.
- Ensure she does not claim to overhear previous conversations.

### Step 0.3 — Write Passenger prompt v1
- Establish personality.
- Establish knowledge boundaries.
- Establish emotional restraint.
- Define how she responds to admissions, denial, anger, and silence.
- Prevent a fixed scripted ending.

### Step 0.4 — Create three test transcripts
- Cooperative.
- Short-circuiting.
- Adversarial.

### Step 0.5 — Run prompt tests
- Test repeated generations.
- Compare responses.
- Identify generic or scripted behaviour.
- Revise the prompt.
- Record accepted and rejected examples.

### Step 0.6 — Investigate ConversationRelay voices
- Identify available providers and voices.
- Select candidate voices for all four characters.
- Audition them together.
- Check pronunciation, latency, and naturalness.

### Step 0.7 — Confirm Twilio setup
- Confirm ConversationRelay access and onboarding.
- Confirm phone-number availability.
- Confirm public secure WebSocket hosting.
- Confirm current TwiML requirements.
- Confirm relevant webhook and WebSocket signature validation.

**Exit criteria:**
- Passenger prompt passes the three scenario tests.
- Story premise and knowledge boundaries are documented.
- Voice candidates are identified.
- Twilio setup dependencies are known.

## Phase 1 — Minimal live call prototype

**Objective:** Prove that a real caller can speak to Elias and then to the Passenger.

Do not implement the full story.

### Step 1.1 — Create project repository
- Set up backend project.
- Set up environment configuration.
- Add dependency management.
- Add basic logging.
- Add health endpoint.
- Add development instructions.

### Step 1.2 — Configure Twilio
- Configure the inbound number.
- Configure the inbound webhook.
- Configure the public WebSocket endpoint.
- Configure ConversationRelay.
- Validate webhook signatures.

### Step 1.3 — Implement inbound call
- Receive the inbound call.
- Return TwiML.
- Start Elias's ConversationRelay session.
- Confirm that the caller can hear Elias.

### Step 1.4 — Implement Elias conversation
- Connect to the selected LLM.
- Use Elias's prompt.
- Receive caller transcripts.
- Generate responses.
- Stream responses to ConversationRelay.
- Test interruptions.

### Step 1.5 — Implement Passenger session
- Configure Passenger prompt.
- Configure Passenger voice.
- Start Passenger ConversationRelay through Redirect.
- Pass minimal test context.
- Confirm the caller can speak to her naturally.

### Step 1.6 — Return to Elias
- End Passenger session.
- Redirect to Elias.
- Restore Elias's conversation context.
- Confirm the caller can continue.

**Exit criteria:**
- A real phone call works.
- Elias speaks naturally.
- Passenger speaks naturally.
- The caller can transition between them.
- No custom audio pipeline is required.

## Phase 2 — Complete character loop

**Objective:** Add Conductor and Stationmaster and implement the actual story.

### Step 2.1 — Implement character configuration
- Add Conductor prompt.
- Add Stationmaster prompt.
- Add Passenger prompt.
- Add individual voice configurations.
- Ensure all character sessions use the same application framework.

### Step 2.2 — Implement routing
- Receive caller descriptions.
- Invoke interpretation logic.
- Validate selected destination.
- Support clarification.
- Prevent unsupported routes.

### Step 2.3 — Implement line-count state
- Initialise three available lines.
- Consume a line at the agreed successful-connection point.
- Reject connections when no lines remain.
- Ensure failed connections do not consume lines.
- Make transitions idempotent.

### Step 2.4 — Implement conversation history
- Persist caller descriptions.
- Persist caller questions and statements.
- Persist character responses.
- Record connection order.
- Preserve explicit admissions.

### Step 2.5 — Implement handoff context
- Construct context for each new character.
- Separate personal knowledge from application-provided information.
- Pass relevant previous dialogue.
- Avoid false claims that characters overheard earlier conversations.

### Step 2.6 — Implement Elias return behaviour
- Resume Elias after every completed character connection.
- Report remaining lines accurately.
- Maintain a natural conversational transition.

### Step 2.7 — Test complete default story
Run the full sequence:
- Caller → Elias.
- Elias → Conductor.
- Conductor → Elias.
- Elias → Stationmaster.
- Stationmaster → Elias.
- Elias → Passenger.
- Passenger conversation.

**Exit criteria:**
- The three-line mechanic works.
- All four characters have distinct prompts and voices.
- Context survives transitions.
- The default story can be completed in a real call.

## Phase 3 — Story and prompt quality

**Objective:** Ensure the experience is an interactive story rather than a fixed script.

### Step 3.1 — Test cooperative caller
- Follow the intended story progression.
- Verify emotional escalation.
- Verify Passenger response.

### Step 3.2 — Test short-circuit caller
- Ask for Passenger immediately.
- Verify the system permits a reasonable shortcut.
- Verify the story still makes sense.
- Verify Passenger's context differs.

### Step 3.3 — Test adversarial caller
- Reject Elias's interpretation.
- Give ambiguous descriptions.
- Challenge character statements.
- Verify the story remains coherent.

### Step 3.4 — Test unexpected admissions
- Caller admits boarding the train early.
- Caller denies boarding.
- Caller says they never intended to meet her.
- Caller expresses anger.
- Caller expresses regret.
- Caller refuses to answer.

### Step 3.5 — Tune character behaviour
- Remove repetitive responses.
- Remove forced exposition.
- Remove generic emotional language.
- Ensure characters do not share identical speech patterns.
- Ensure the Passenger does not automatically forgive the caller.

### Step 3.6 — Validate narrative endings
Test:
- Passenger reached on the third line.
- Passenger reached on the first line.
- Caller refuses Passenger.
- Caller disconnects early.
- Caller runs out of lines.
- Caller does not make the expected admission.

**Exit criteria:**
- The story works across different caller behaviours.
- The Passenger is context-sensitive.
- No critical knowledge-boundary violations remain.
- The characters sound distinct.

## Phase 4 — Transfer upgrade investigation

**Objective:** Determine whether `<Dial><Application>` materially improves the experience.

### Step 4.1 — Preserve working Redirect version
- Tag or branch the working implementation.
- Record known-good behaviour.
- Keep it deployable.

### Step 4.2 — Implement child call leg
- Configure TwiML Application.
- Start child call using `<Dial><Application>`.
- Pass parent call/session identifier.
- Identify the active character.

### Step 4.3 — Run character ConversationRelay
- Start the selected character session.
- Verify context retrieval.
- Verify child CallSid association.

### Step 4.4 — Implement child termination
- End ConversationRelay.
- Verify child call termination.
- Verify relevant action callbacks.

### Step 4.5 — Return parent call to Elias
- Handle parent Dial action callback.
- Restore Elias.
- Verify line count.
- Verify conversation history.

### Step 4.6 — Test failure modes
- Child call fails.
- Child ends early.
- Caller hangs up.
- Callback arrives twice.
- WebSocket disconnects.
- Parent call remains active.
- Child call does not terminate as expected.

### Step 4.7 — Compare sensory experience
Compare Redirect and Dial/Application:
- Time between characters.
- Audible transition.
- Caller perception.
- Reliability.
- Implementation complexity.

**Exit criteria:**
- Dial/Application works reliably and improves the experience enough to justify its complexity.

If it does not meet that bar, keep Redirect.

## Phase 5 — Frontend visualizer

**Objective:** Make the call experience legible in the demo.

### Step 5.1 — Build one-page interface
- Project title.
- Three-line indicator.
- Active character.
- Caller descriptions.
- Connection history.

### Step 5.2 — Implement event updates
- Receive backend state events.
- Update active character.
- Update line count.
- Display descriptions.
- Display completed connections.

### Step 5.3 — Validate event accuracy
- No fake transitions.
- No frontend-only line consumption.
- No events displayed before the backend confirms them.
- Reconnect the visualizer without changing call state.

### Step 5.4 — Visual polish
- Restrained visual design.
- Old exchange / railway-inspired visual identity.
- Clear typography.
- Minimal animation.
- No distracting dashboards or charts.

**Exit criteria:**
- The visualizer accurately reflects the live call.
- Judges can understand the mechanic at a glance.

## Phase 6 — Reliability and performance

**Objective:** Ensure the experience is dependable enough for judges.

### Step 6.1 — Latency measurement
Measure:
- End of caller speech to first model response.
- First model token to first generated speech.
- Total response time.
- Character transition duration.

Do not assume a target is achieved without measurement.

### Step 6.2 — Interruption testing
- Caller interrupts Elias.
- Caller interrupts an NPC.
- Caller speaks during generated speech.
- Verify previous generation is cancelled or superseded correctly.

### Step 6.3 — Reconnection testing
- Drop WebSocket.
- Reconnect where supported.
- Restore session.
- Avoid duplicate responses.

### Step 6.4 — Call lifecycle testing
- Normal call completion.
- Caller hangs up.
- Character session ends.
- Transfer fails.
- Backend returns an error.

### Step 6.5 — State integrity testing
- No negative line count.
- No duplicate line consumption.
- No invalid character IDs.
- No lost completed connections.
- No incorrect Passenger context.

### Step 6.6 — Load and concurrency check
- Test more than one simultaneous caller.
- Verify session isolation.
- Verify no cross-call context leakage.

**Exit criteria:**
- No critical call-flow failures.
- No cross-session data leakage.
- Recovery paths behave predictably.
- Measured latency is acceptable for the demo.

## Phase 7 — Demo and submission

**Objective:** Produce a compelling, working three-minute hackathon submission.

### Step 7.1 — Prepare demo scenario
Use the cooperative story path for the primary demonstration.

The demo should show:
- Elias answering.
- Caller description.
- Conductor connection.
- Stationmaster connection.
- Passenger connection.
- Emotional payoff.

### Step 7.2 — Record working call
- Record actual telephone audio.
- Record the live visualizer.
- Capture the character transitions.
- Ensure the first 10–15 seconds show the product working.

### Step 7.3 — Edit demo video
Suggested structure:

| Time | Content |
|---|---|
| 0:00–0:15 | Cold open with an emotionally compelling exchange |
| 0:15–0:35 | Elias answers and explains three lines |
| 0:35–1:05 | First connection — Conductor |
| 1:05–1:35 | Second connection — Stationmaster |
| 1:35–2:15 | Final connection — Passenger |
| 2:15–2:40 | Brief technical explanation of Twilio architecture |
| 2:40–3:00 | Invitation to call and try a different description |

This is a proposed edit structure. Actual dialogue duration must be measured.

### Step 7.4 — Technical explanation
Show that:
- Twilio Programmable Voice handles the call.
- ConversationRelay handles speech interaction.
- The backend interprets descriptions and manages story state.
- Each character has a distinct voice and prompt.
- Twilio call control moves the caller between characters.

Do not spend the demo explaining implementation details at the expense of the experience.

### Step 7.5 — Submission preparation
- Public source repository.
- Open-source license.
- Working deployed application.
- Public phone number or supported judge access method.
- Public YouTube demo under three minutes.
- Project description.
- Setup and test instructions.
- Required credentials or access instructions, if applicable.

**Exit criteria:**
- Judges can access the working experience.
- Demo is under the time limit.
- Video demonstrates a real working call.
- Repository contains the implementation and setup instructions.

---

# 11. Testing Strategy

Testing should cover both software correctness and narrative quality.

## 11.1 Functional tests

- Inbound call succeeds.
- Elias starts.
- Caller transcript reaches backend.
- LLM response reaches ConversationRelay.
- Character connection starts.
- Caller returns to Elias.
- Line count updates.
- Passenger receives correct context.
- Call ends cleanly.

## 11.2 State tests

- Three lines initialise correctly.
- A successful connection consumes one line.
- Failed connection does not consume a line.
- Duplicate callbacks do not consume multiple lines.
- No connections are allowed after exhaustion unless the design explicitly permits an alternative ending.
- Concurrent calls have isolated state.

## 11.3 Narrative tests

- Elias does not route randomly.
- Conductor does not know the caller's private history.
- Stationmaster does not know facts he could not know.
- Passenger does not pretend to overhear previous conversations.
- Passenger responds differently to different caller histories.
- The story remains coherent if the intended sequence is skipped.
- The ending is not forced.

## 11.4 Voice tests

- Voices are distinguishable.
- Pronunciation is natural.
- Speaking rhythm suits the character.
- No character sounds excessively synthetic or theatrical.
- Response latency does not destroy conversational flow.

## 11.5 Demo tests

- Phone number works from an external phone.
- Demo path can be repeated.
- Visualizer reflects actual call state.
- Video audio is clear.
- No unrehearsed failure occurs in the main demo path.

---

# 12. Open Investigation Register

These items must not be silently converted into implementation assumptions.

| ID | Question | Priority | Required resolution |
|---|---|---|---|
| OI-01 | What exactly causes the exchange to close? | Critical | Final story decision |
| OI-02 | How does the Passenger know the caller is coming? | Critical | Knowledge and narrative rules |
| OI-03 | Does the Passenger prompt produce genuinely different responses? | Critical | Three transcript tests |
| OI-04 | Which voices are available through ConversationRelay? | High | Current voice catalogue and auditions |
| OI-05 | Does Redirect create an acceptable audible transition? | High | Real call test |
| OI-06 | Can Dial/Application return reliably to Elias? | High | End-to-end prototype |
| OI-07 | What is the exact line-consumption event? | High | State-machine decision |
| OI-08 | How much previous dialogue should be passed to Passenger? | High | Prompt and context experiments |
| OI-09 | Which LLM and model settings provide adequate latency and dialogue quality? | High | Comparative test |
| OI-10 | What is the actual call cost for a typical demo? | Medium | Current pricing calculation |
| OI-11 | Which hosting configuration best supports persistent WebSockets? | Medium | Deployment test |
| OI-12 | What is the final early-disconnect ending? | Medium | Story decision |
| OI-13 | What is the final judge access mechanism? | Medium | Hackathon submission validation |

Each item should have:
- An owner.
- A test or research method.
- A result.
- A decision.
- A status.

---

# 13. Proposed Repository Structure

The following is a starting proposal, not a frozen implementation requirement.

```text
the-last-line/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   │
│   │   ├── api/
│   │   │   ├── inbound.py
│   │   │   ├── character.py
│   │   │   └── events.py
│   │   │
│   │   ├── voice/
│   │   │   ├── conversation_relay.py
│   │   │   ├── twiml.py
│   │   │   └── call_control.py
│   │   │
│   │   ├── characters/
│   │   │   ├── registry.py
│   │   │   ├── elias.py
│   │   │   ├── conductor.py
│   │   │   ├── stationmaster.py
│   │   │   └── passenger.py
│   │   │
│   │   ├── engine/
│   │   │   ├── llm.py
│   │   │   ├── routing.py
│   │   │   ├── context.py
│   │   │   └── session.py
│   │   │
│   │   ├── persistence/
│   │   │   ├── models.py
│   │   │   └── repository.py
│   │   │
│   │   └── security/
│   │       └── twilio_validation.py
│   │
│   ├── tests/
│   ├── requirements.txt
│   └── README.md
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── types/
│   └── package.json
│
├── story/
│   ├── premise.md
│   ├── character-bibles.md
│   ├── passenger-prompt.md
│   ├── test-transcripts/
│   └── approved-dialogue.md
│
├── docs/
│   ├── architecture.md
│   ├── call-flow.md
│   ├── setup.md
│   └── demo-script.md
│
└── README.md
```

The exact module boundaries may change after the first prototype.

---

# 14. Acceptance Criteria for the Complete Product

The project is ready for submission when all of the following are true.

## Product
- A caller can dial the application.
- Elias answers and establishes the three-line constraint.
- The caller can describe the person naturally.
- Elias interprets the description and selects a valid character.
- The caller can interact with the selected character.
- The caller returns to Elias.
- The line count is accurate.
- All four characters are meaningfully distinct.

## Narrative
- The default story progression is coherent.
- The Passenger responds to actual caller context.
- The caller's admission has emotional significance.
- The experience does not rely on a hidden mystery or arbitrary puzzle.
- Short-circuit and adversarial callers do not break the story.
- The Passenger does not claim knowledge she cannot possess.

## Technical
- Twilio Programmable Voice is used for the call.
- ConversationRelay is used for speech interaction.
- Call transitions are controlled by Twilio.
- State survives transitions.
- Session isolation is correct.
- Twilio request validation is implemented.
- Failure and disconnect handling are tested.
- No critical state corruption occurs.

## Demo
- A real call is shown.
- The character transitions are audible.
- The visualizer reflects the actual call.
- The demo is under three minutes.
- Judges have a working access route.
- The repository and setup instructions are public.

---

# 15. Final Implementation Principles

1. **Validate the story before building the full application.**
2. **The Passenger is the highest-risk character.**
3. **Use Redirect for the first working prototype.**
4. **Treat Dial/Application as an optional upgrade.**
5. **Use ConversationRelay rather than building custom speech infrastructure.**
6. **Use one backend and one LLM integration initially.**
7. **Keep authoritative state in the backend.**
8. **Never let the LLM control line counts or call lifecycle.**
9. **Preserve actual dialogue context across connections.**
10. **Do not give characters knowledge they could not reasonably possess.**
11. **Build the visualizer only to make the voice experience easier to understand.**
12. **Do not add features merely to demonstrate more Twilio products.**
13. **Measure latency, connection behaviour, and reliability instead of assuming them.**
14. **Keep a working fallback before attempting a risky transfer upgrade.**
15. **The demo must make judges want to call and try a different description.**

---

# 16. Immediate Next Actions

The first work should be:

1. Resolve the remaining story questions around the closing exchange and the Passenger's awareness.
2. Write Passenger prompt v1.
3. Create the cooperative, short-circuit, and adversarial transcripts.
4. Run and evaluate the Passenger prompt.
5. Record the prompt findings and revise it.
6. Audition ConversationRelay voices.
7. Build the minimal Elias-to-Passenger Redirect prototype.
8. Only then expand to the complete three-character loop.

**The first milestone is not a complete game. It is proof that a real caller can reach the Passenger and have a conversation that feels specific to what they have said.**

If that works, the rest of the project has a strong foundation. If it does not, we should fix the story and character behaviour before adding more infrastructure.

### How to use this document

This is the master working specification, not yet a frozen engineering contract. The developer should not implement every section in parallel.

The immediate work is Phase 0: resolve the story's open questions and validate the Passenger. The first code milestone comes after that.

I would preserve this document as the baseline and make subsequent changes explicitly against it, rather than repeatedly rewriting the entire plan or allowing unresolved assumptions to become requirements.

