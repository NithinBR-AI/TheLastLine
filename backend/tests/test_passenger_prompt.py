"""Guards on story/passenger-prompt.md, which the benchmark and the app both read."""
import re
from pathlib import Path

PROMPT_FILE = Path(__file__).resolve().parents[2] / "story" / "passenger-prompt.md"


def _prompt() -> str:
    text = PROMPT_FILE.read_text(encoding="utf-8")
    m = re.search(r"<!-- PROMPT START -->(.*?)<!-- PROMPT END -->", text, re.DOTALL)
    assert m, "prompt markers missing"
    return m.group(1)


def test_prompt_has_exactly_one_context_placeholder():
    assert _prompt().count("{{context}}") == 1


def test_prompt_has_no_other_placeholders():
    assert set(re.findall(r"\{\{(\w+)\}\}", _prompt())) == {"context"}


def test_prompt_contains_no_stage_direction_examples():
    # v4 lesson: sample sentences get copied by the model word for word.
    assert "*pause*" not in _prompt()
