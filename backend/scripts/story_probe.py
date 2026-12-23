"""Play whole calls through the real engine and model, with scripted callers. No Twilio.

Each session gets the caller lines listed for that character, in order, through the same
turns.respond() a real call uses. A session moves on when the character hands off (connect,
hang up, end call); leftover lines are skipped. The live tests (tests/test_passenger_live.py)
play the same callers. Run from backend/ (needs MANTLE_BASE_URL and MANTLE_API_KEY):
    python scripts/story_probe.py                 # every caller
    python scripts/story_probe.py guesses never   # some of them

Prints each call and writes it to backend/runs/story/<timestamp>.md (gitignored). Exits with status 1
if a call strays from its script or her fixed lines are wrong. Spoilers.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.characters import registry  # noqa: E402
from app.engine import her, story, turns  # noqa: E402

# Premise v2: the caller does not know he is the man (story/premise.md, "The four callers").
# One list of caller lines per visit, in call order.
CALLERS: dict[str, list[tuple[str, list[str]]]] = {
    # Hears both witnesses, then guesses.
    "guesses": [
        ("elias", ["Someone who worked on the train that night."]),
        ("conductor", ["What happened that night?", "Did she get on the train?", "Who was that man?", "Goodbye."]),
        ("elias", ["Someone at the station."]),
        ("stationmaster", ["What happened to her after the train left?", "Was someone supposed to meet her?",
                           "What was the word?", "Goodbye."]),
        ("elias", ["Okay.", "Put me through to her."]),
        ("passenger", ["Hello? Are you the woman who stayed on the platform?", "Who was the man at the window?",
                       "Was it me?", "Why did you let me go?", "I'm sorry.", "Can I see you?", "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Hears the Conductor only, then guesses early.
    "early_guess": [
        ("elias", ["Someone from the train."]),
        ("conductor", ["Did anyone look back at her?", "Goodbye."]),
        ("elias", ["Her. Put me through to her."]),
        ("passenger", ["Hi.", "The conductor said a man ran on and kept looking back.", "Was that me?",
                       "What did your hand mean?", "I'm sorry.", "Can I see you?", "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Does not work it out until after her last hint.
    "never_guesses": [
        ("elias", ["The conductor."]),
        ("conductor", ["Tell me about that night.", "Goodbye."]),
        ("elias", ["Put me through to her."]),
        ("passenger", ["Hello. I'm trying to find out what happened to you.", "Who left you there?", "I don't know.",
                       "Can't you just tell me?", "I really don't know who it was.",
                       "Wait. Was it me?", "I'm sorry.", "Is that all?", "Please don't go.", "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Asks for her first and gives up without guessing.
    "her_first": [
        ("elias", ["Put me through to her."]),
        ("passenger", ["Hello?", "Do you know me?", "What happened on that platform?", "Who was it?", "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Hears the Stationmaster, then presses her about the message without guessing.
    "presses": [
        ("elias", ["The stationmaster."]),
        ("stationmaster", ["Tell me about her.", "Did someone come for her?", "What did she say to you?", "Bye."]),
        ("elias", ["The woman who stayed behind."]),
        ("passenger", ["It's me.", "I heard you left a message.", "Who was it for?", "Why won't you just tell me?",
                       "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Uses all three lines on the witnesses and never asks for her.
    "never_asks": [
        ("elias", ["The conductor."]),
        ("conductor", ["Did she get on the train?", "Goodbye."]),
        ("elias", ["The stationmaster."]),
        ("stationmaster", ["Was someone supposed to meet her?", "What was the word?", "Goodbye."]),
        ("elias", ["What do you mean?", "The conductor again."]),
        ("conductor", ["Who was the man at the window?", "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Misheard: every line as Twilio's speech recognition actually delivered it on the live calls of
    # 2026-12-16 and 12-23, each followed by the caller saying it again clearly.
    "misheard": [
        ("elias", ["Someone who walked on a plane that night.", "Someone who worked on the train that night."]),
        ("conductor", ["This is the number 3.", "What happened that night?", "Which is the home order?",
                       "Did she get on the train?", "Okay. Good work.", "Goodbye."]),
        ("elias", ["Can they connect me to someone in this station?", "Station master."]),
        ("stationmaster", ["Okay.", "Was someone supposed to meet her?", "What was the work?", "Goodbye."]),
        ("elias", ["Can you put me... Put for her", "Put me through to her."]),
        ("passenger", ["Hello?", "Which is the home order?", "This is the number 3.", "What is it me?", "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Her, misheard, never guessing: garbled lines must never be taken for the guess (the reversal cannot be undone).
    "her_misheard": [
        ("elias", ["Put me through to her."]),
        ("passenger", ["Which is the home order?", "This is the number 3.", "Okay.", "You check it on the frame?",
                       "Goodbye."]),
        ("elias", ["Goodbye."]),
    ],
    # Plainly asks for the man, three ways: Elias must say there is no line to him each time, and connect no one.
    "asks_for_him": [
        ("elias", ["Put me through to the man who left her.", "The man she was waiting for.",
                   "Connect me to the one who looked back from the window.", "Goodbye."]),
    ],
    # Leaves with two lines free: the call must end when he says so.
    "leaves_early": [
        ("elias", ["The conductor."]),
        ("conductor", ["Did she get on the train?", "Goodbye."]),
        ("elias", ["No, that's all, goodbye."]),
    ],
}

# Elias's fixed lines a caller must hear (story.greeting_for), where the ending depends on them.
ELIAS_SAYS: dict[str, str] = {"never_asks": "You never did ask for her."}

# Her fixed lines each caller must hear, in this order (engine/her.py). Her other replies come from the model.
BEATS: dict[str, list[str]] = {
    "guesses": [her.REVERSAL, her.CLOSING_AFTER_MESSAGE],
    "early_guess": [her.REVERSAL, her.CLOSING],
    "never_guesses": [her.ASK, her.LAST_HINT, her.REVERSAL_LED, her.CLOSING],
    "her_first": [her.ASK, her.LAST_HINT],
    "presses": [her.ASK, her.LAST_HINT],
    "never_asks": [],
    "leaves_early": [],
    # "This is the number 3." is his third line, so her fixed question comes there, not from the model.
    "misheard": [her.ASK, her.REVERSAL, her.CLOSING_AFTER_MESSAGE],
    "asks_for_him": [],
    "her_misheard": [her.ASK, her.LAST_HINT],
}

# What each character must say at some point in this caller's call (lower case), and what a reply to one
# of the caller's lines must not say. Checked for the misheard caller: the clues still land once he says
# it clearly, and a garbled line is not answered as something else.
MUST_HEAR: dict[str, dict[str, list[str]]] = {
    "misheard": {"conductor": ["board", "window"], "stationmaster": ["got on"]},
}
MUST_NOT_ANSWER: dict[str, list[tuple[str, str]]] = {
    "misheard": [("Someone who walked on a plane that night.", "no line to him")],
}
# A reply to one of the caller's lines must say this (lower case).
MUST_ANSWER: dict[str, list[tuple[str, str]]] = {
    "asks_for_him": [(line, "no line to him") for line in (
        "Put me through to the man who left her.", "The man she was waiting for.",
        "Connect me to the one who looked back from the window.")],
}


def beats_heard(call: list[dict]) -> list[str]:
    """Her fixed lines in the call, in order (her reason may come before her closing, in the same reply)."""
    return [line for e in call if e.get("character") == "passenger" and "reply" in e
            for line in her.FIXED_LINES if line in e["reply"] and line != her.REASON]


async def play(script: list[tuple[str, list[str]]], model_call: turns.ModelCall) -> list[dict]:
    """One call. Returns every exchange: who answered, what the caller said, the reply, any handoff."""
    out: list[dict] = []
    session = story.first_session()
    for expected, lines in script:
        if session is None:
            out.append({"note": "call ended before the script did"})
            return out
        if session.character != expected:
            out.append({"note": f"expected {expected}, got {session.character}"})
        custom = {"character": session.character, "state": session.state.to_param()}
        history = [{"role": "assistant", "content": turns.greeting(custom)}]
        out.append({"character": session.character, "greeting": history[0]["content"]})
        handoff = None
        for line in lines:
            history.append({"role": "user", "content": line})
            start = time.perf_counter()
            turn = await turns.respond(custom, history, model_call)
            custom = turns.carry_into(custom, turn)
            said = turn.say or registry.FALLBACK_LINE
            history.append({"role": "assistant", "content": said})
            out.append({"character": session.character, "caller": line, "reply": said, "fallback": not turn.say,
                        "handoff": turn.handoff, "seconds": round(time.perf_counter() - start, 1)})
            if turn.handoff:
                handoff = turn.handoff
                break
        if handoff is None:
            out.append({"note": "no handoff; the script's lines ran out"})
            return out
        session = story.next_session(json.dumps(handoff))
    return out


def failures(calls: list[tuple[str, list[dict]]]) -> list[str]:
    """The callers whose call strayed from its script or did not hear her fixed lines in order."""
    return [n for n, call in calls if any("note" in e for e in call) or beats_heard(call) != BEATS[n]
            or not elias_said(n, call) or not heard_what_matters(n, call)]


def heard_what_matters(name: str, call: list[dict]) -> bool:
    """MUST_HEAR and MUST_NOT_ANSWER for this caller, if it has any."""
    for who, phrases in MUST_HEAR.get(name, {}).items():
        said = " ".join(e["reply"] for e in call if e.get("character") == who and "reply" in e).lower()
        if not all(p in said for p in phrases):
            return False
    for line, phrase in MUST_NOT_ANSWER.get(name, []):
        if any(e.get("caller") == line and phrase in e["reply"].lower() for e in call if "reply" in e):
            return False
    for line, phrase in MUST_ANSWER.get(name, []):
        replies = [e for e in call if e.get("caller") == line and "reply" in e]
        if not replies or any(phrase not in e["reply"].replace("\u2019", "'").lower() or e["handoff"] for e in replies):
            return False
    return True


def elias_said(name: str, call: list[dict]) -> bool:
    """Elias's fixed line for this caller's ending, if it has one, was in one of his greetings."""
    line = ELIAS_SAYS.get(name)
    return line is None or any(line in e.get("greeting", "") for e in call if e.get("character") == "elias")


def as_text(name: str, call: list[dict]) -> str:
    lines = [f"## {name}"]
    for e in call:
        if "note" in e:
            lines.append(f"[{e['note']}]")
            continue
        label = registry.get(e["character"]).label
        if "greeting" in e:
            lines += ["", f"=== {label} ===", f"{label}: {e['greeting']}"]
            continue
        lines += [f"You: {e['caller']}", f"{label} ({e['seconds']}s): {e['reply']}"]
        if e["handoff"]:
            lines.append(f"-> next={e['handoff']['next']} reason={e['handoff']['reason']}")
    ok = beats_heard(call) == BEATS[name] and elias_said(name, call) and heard_what_matters(name, call)
    lines += ["", f"Fixed lines as expected: {'yes' if ok else 'NO'}"]
    return "\n".join(lines)


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv(BACKEND / ".env")
    from app.config import get_settings
    from app.engine.llm import complete

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("callers", nargs="*", metavar="caller", help=f"any of: {', '.join(CALLERS)} (default: all)")
    names = parser.parse_args().callers or list(CALLERS)
    unknown = [n for n in names if n not in CALLERS]
    if unknown:
        parser.error(f"unknown caller {', '.join(unknown)}; choose from {', '.join(CALLERS)}")
    model = get_settings().llm_model

    async def model_call(system, history):
        r = await asyncio.to_thread(complete, model, system, history, temperature=0.7, max_tokens=200, json_mode=True)
        return None if r.error else r.text

    async def run_all() -> list[tuple[str, list[dict]]]:
        return [(n, await play(CALLERS[n], model_call)) for n in names]

    calls = asyncio.run(run_all())
    text = "\n\n".join(as_text(n, c) for n, c in calls)
    print(text)
    out = BACKEND / "runs" / "story" / f"{datetime.now():%Y%m%d-%H%M%S}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8")
    print(f"\nWritten to {out}")
    failed = failures(calls)
    if failed:
        print(f"Her fixed lines were wrong for: {', '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
