"""The three Passenger test scenarios (spec Section 5.4) and the loader that reads them."""
from __future__ import annotations

import pytest

from tests.conftest import SCENARIO_DIR

SCENARIOS = ["01-cooperative", "02-short-circuit", "03-adversarial"]


def test_exactly_the_three_required_scenarios_exist():
    assert sorted(p.stem for p in SCENARIO_DIR.glob("0*.md")) == SCENARIOS


@pytest.fixture(params=SCENARIOS)
def scenario(request, bench):
    return bench.load_scenario(SCENARIO_DIR / f"{request.param}.md")


def test_scenario_has_context_and_enough_turns(scenario):
    assert scenario["context"].strip()
    assert len(scenario["turns"]) >= 4
    assert all(t.strip() for t in scenario["turns"])


def test_scenario_context_holds_only_the_operators_note(scenario):
    """Option 1: nothing the Conductor or Stationmaster said, nothing the caller said elsewhere."""
    ctx = scenario["context"].lower()
    assert ctx.startswith("the operator told you")
    for banned in ("conductor said", "stationmaster said", "caller said", "lines used"):
        assert banned not in ctx


def test_short_circuit_scenario_says_caller_reached_her_first(bench):
    s = bench.load_scenario(SCENARIO_DIR / "02-short-circuit.md")
    assert "reached you first" in s["context"].lower()


def test_cooperative_scenario_ends_with_an_admission_after_the_stationmaster_news(bench):
    s = bench.load_scenario(SCENARIO_DIR / "01-cooperative.md")
    joined = " | ".join(s["turns"]).lower()
    assert "marked absent" in joined, "caller brings the Stationmaster's words himself"
    assert "i got on the train" in joined
    assert joined.index("marked absent") < joined.index("i got on the train")


def test_adversarial_scenario_never_admits_boarding(bench):
    s = bench.load_scenario(SCENARIO_DIR / "03-adversarial.md")
    joined = " ".join(s["turns"]).lower()
    assert "got on" not in joined and "i boarded" not in joined


def test_short_circuit_scenario_never_admits_boarding(bench):
    s = bench.load_scenario(SCENARIO_DIR / "02-short-circuit.md")
    assert "got on" not in " ".join(s["turns"]).lower()
