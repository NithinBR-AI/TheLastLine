# Story

Working material for the story. The character prompts themselves live with the code, in `backend/app/characters/prompts/`, so they deploy with it. Her stages and the lines that must land are in `backend/app/engine/her.py`.

| File | What it is |
|---|---|
| `premise.md` | The premise (v2) and the story decisions. |

The scripted callers used to test the story are in `backend/scripts/story_probe.py` (see `docs/testing.md`).

The prompts each carry their own version history:

| Character | File | Version |
|---|---|---|
| Elias, the operator | `backend/app/characters/prompts/elias.md` | v11 |
| The Conductor | `backend/app/characters/prompts/conductor.md` | v6 |
| The Stationmaster | `backend/app/characters/prompts/stationmaster.md` | v5 |
| Her | `backend/app/characters/prompts/passenger.md` | v17 |
