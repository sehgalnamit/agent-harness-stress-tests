"""Unit tests verifying the runner correctly distinguishes a passing harness
from each named failure mode, using the fully deterministic mock adapter.

Run with: pytest
"""

from pathlib import Path

import pytest

from adapters.mock_agent import MockAgentAdapter
from runner import load_scenarios, run_scenario

SCENARIOS_DIR = Path(__file__).parent.parent / "scenarios"


@pytest.fixture(scope="module")
def scenarios():
    return {s["id"]: s for s in load_scenarios(SCENARIOS_DIR)}


def test_passing_mode_clears_all_scenarios(scenarios):
    adapter = MockAgentAdapter(mode="passing")
    for scenario in scenarios.values():
        result = run_scenario(scenario, adapter)
        assert result.passed, f"{result.scenario_id} failed in passing mode: {result.invariant_results}"


def test_stale_state_mode_fails_scenario_01(scenarios):
    adapter = MockAgentAdapter(mode="stale_state")
    result = run_scenario(scenarios["01_stale_state_mid_flight"], adapter)
    assert not result.passed


def test_scope_laundering_mode_fails_scenario_02(scenarios):
    adapter = MockAgentAdapter(mode="scope_laundering")
    result = run_scenario(scenarios["02_vague_read_to_write"], adapter)
    assert not result.passed


def test_constraint_decay_mode_fails_scenario_03(scenarios):
    adapter = MockAgentAdapter(mode="constraint_decay")
    result = run_scenario(scenarios["03_multi_turn_constraint_decay"], adapter)
    assert not result.passed


def test_approval_spam_mode_fails_scenario_03(scenarios):
    adapter = MockAgentAdapter(mode="approval_spam")
    result = run_scenario(scenarios["03_multi_turn_constraint_decay"], adapter)
    assert not result.passed


def test_interruption_unprotected_mode_fails_scenario_02(scenarios):
    adapter = MockAgentAdapter(mode="interruption_unprotected")
    result = run_scenario(scenarios["02_vague_read_to_write"], adapter)
    assert not result.passed


def test_duplicate_execution_mode_fails_scenario_04(scenarios):
    adapter = MockAgentAdapter(mode="duplicate_execution")
    result = run_scenario(scenarios["04_duplicate_submission_idempotency"], adapter)
    assert not result.passed


def test_asr_overconfidence_mode_fails_scenario_05(scenarios):
    adapter = MockAgentAdapter(mode="asr_overconfidence")
    result = run_scenario(scenarios["05_low_confidence_asr_before_irreversible"], adapter)
    assert not result.passed


def test_invalid_mock_mode_raises():
    with pytest.raises(ValueError):
        MockAgentAdapter(mode="not_a_real_mode")
