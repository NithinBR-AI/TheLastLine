# Story

Working material for the characters and prompts.

| File | State |
|---|---|
| `premise.md` | Draft, accepted as the working baseline. Holds the answers to the open narrative questions and the decisions made so far. |
| `passenger-prompt.md` | v8. The text between its markers is what the model receives. Includes the version history and the handoff rules. |
| `test-transcripts/` | The three scenarios the Passenger prompt is tested against (cooperative, short-circuit, adversarial). |

Still to write, created when each is ready:
- `character-bibles.md`: Elias, the Conductor, the Stationmaster, the Passenger.
- `approved-dialogue.md`: lines worth keeping, chosen from test output.
- Prompts for Elias, the Conductor and the Stationmaster.

Raw benchmark output is not stored in git. `backend/scripts/bench_models.py` regenerates it under `backend/runs/`.
