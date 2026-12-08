# The Last Line: Stack and Hosting (v0.1, draft)

Companion to `product-spec.md` (product and story spec, copied unchanged from `lasline.md`) and `00-platform-findings.md`.
This document covers the stack, hosting, and how they differ from `product-spec.md` Section 6.2.

## 1. Constraints
- Budget: Twilio $25 promo plus the owner's AWS credits ($150, 2 years). No other spend.
- No tunneling (work laptop). All real calls go through a deployed host.
- LLM: AWS Mantle endpoint behind a single adapter module.
- Local work (prompts, state logic, tests) must need no public host.

## 2. Stack decisions

| Layer | `product-spec.md` proposal | This document | Reason |
|---|---|---|---|
| Telephony and voice | Twilio Programmable Voice + ConversationRelay | Same | |
| Backend | Python + FastAPI | Same, unless spike S0 shows Vercel cannot hold a Python WebSocket, in which case TypeScript or the fallback host | |
| LLM | One model, one integration | AWS Mantle behind `llm.py` | Owner's access |
| State | PostgreSQL | PostgreSQL on Neon (owner has access), behind a repository interface. SQLite for local tests only. DynamoDB or a key-value store remains an alternative if Neon proves a problem. | State is small: line count, connection history, caller statements. Container disks are not assumed to persist, so state must live off-host. Neon keeps the original spec's PostgreSQL choice and works from any host. Unverified: free-tier limits, cold-start delay after idle (could add latency to the first turn of a call; test in S0), and whether the work laptop can reach Neon. |
| Frontend visualizer | React + TypeScript on Vercel, live push | Optional, built last. Static page that polls a `GET /state?session=...` route every 1 to 2 s. | Polling works on any host and survives serverless time limits. Live push (SSE) would hold a connection open. |
| Hosting | One always-on backend host | Vercel Hobby first (free). Lightsail container service as fallback. | See Section 3. |
| Sound | Hosted short audio clip | Static file served by the backend or the page host | |

Not used: Redis, microservices, agent frameworks, user accounts.

## 3. Hosting

The backend must be reachable over HTTPS and `wss://` for the whole call, and through the judging window (Feb 4 to 16). That is what "always-on" means here. It does not mean paid.

| Option | Notes | Status |
|---|---|---|
| Vercel Functions (Hobby, free) | Native WebSocket support, public beta. Max duration 300 s on Hobby. Connections pin to one instance and close at the duration limit. No persistent disk. Docs show a Node example only. Hobby cron runs once per day with up to 59 minutes of slack. | **Try first.** Python WebSocket support unverified. Cron is not needed unless the Passenger callback is built. |
| AWS Lightsail container service (Nano $7/mo, Micro $10/mo per node) | Load-balanced HTTPS endpoint on a default `*.cs.amazonlightsail.com` domain, no custom domain needed. | **Fallback.** WebSocket pass-through on that endpoint is unverified. Confirm credits cover Lightsail. |
| EC2 behind CloudFront | CloudFront gives a default HTTPS domain and supports WebSockets. More setup. | Second fallback |
| ALB + Fargate | HTTPS listener needs a certificate for a domain you own. | Rejected unless a free domain is available |
| AWS App Runner | No WebSocket support, closed to new customers. | Rejected |

Deploy path must work from a locked-down laptop. Preferred: build the container image in GitHub Actions and deploy from the browser console, so local Docker is not needed. Confirm in S0.

Limit for Vercel: no single WebSocket should outlast 300 s. The full story may take 6 to 10 minutes, so if Vercel is used the design must end the session between characters (transition option D in `00-platform-findings.md`), instead of holding one session for the whole call.

## 4. Spikes (evidence stored in `docs/spikes/`)

| ID | Question | Pass criteria |
|---|---|---|
| P0 | Does the Passenger prompt give meaningfully different responses across the three test transcripts (text only, no Twilio)? | Acceptance criteria in `product-spec.md` Section 5.5 |
| S0 | Can the work laptop deploy to the chosen host, and does a Python `/health` plus WebSocket echo work over `wss://` from outside for 3 minutes? | Echo works for 3 minutes. Deploy works from the laptop. |
| S1 | Real call: Elias speaks and listens through CR. | 5 turns, signature validated |
| S2 | Voice audition: four voices that sound clearly different. | Owner picks four voice IDs |
| S3 | Transition options C, D, A (findings Section 3). | One option gives an acceptable audible transition without a dropped call |
| S4 | Interrupt and silence behavior with an emotional, hesitant caller. | No false interrupts in 10 test calls; silence timer works |
| S5 | Latency: end of caller speech to first spoken word. | Measured over 10 turns |
| S6 | Does the Mantle endpoint stream and return valid structured output for routing? | Streaming works; routing JSON valid |

## 5. Plan (dates assume a Dec 8 start)

| Window | Goal |
|---|---|
| Dec 9 to 14 | P0 (prompts in text). S0, S6. |
| Dec 15 to 22 | S1, S2, S3. Pick the transition design. |
| Dec 23 to Jan 5 | Full character loop: routing, line count, handoff context, state store. |
| Jan 6 to 14 | Story and prompt quality passes (`product-spec.md` Phase 3). S4, S5. |
| Jan 15 to 19 | Abuse and cost limits, reconnect, final deploy, optional visualizer. |
| Jan 20 to 24 | Demo script, recording, repo, Devpost text. Submit by Jan 24. |

## 6. Cost and abuse limits
- Cap total call length and calls per number per day. Set Twilio usage triggers. Restrict geo permissions (verify in Twilio's anti-fraud guide).
- Iterate on prompts in text. Use real calls sparingly.
- Secrets in host environment variables only.

## 7. Differences to track in `product-spec.md`
- Section 6.2: keep PostgreSQL (hosted on Neon), and replace live push with polling.
- Section 5.2 (and 6.9): the Passenger's handoff context holds only what Elias deliberately tells her, not the Conductor's or Stationmaster's lines. Tests showed models treat a full record as her memory. The app still records everything. See `story/passenger-prompt.md`, Handoff context.
- Section 6.4: add transition options C and D before A and B.
- Section 12: close OI-11 with the hosting table above once S0 passes.
