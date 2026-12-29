import json
from pathlib import Path

import pytest

from scripts.roi_math import TierEconomics, WorkflowEconomics, compute_tier_roi, validate_receipt
from scripts.run_tier_benchmarks import TIERS, simulate_tier


def test_receipt_validation_flags_synthetic_and_rejects_missing():
    receipt = simulate_tier("insurance_siu_rings", "L3", runs=120, seed=42, commit_sha="abc1234")
    warnings = validate_receipt(receipt)
    assert "NON_PRODUCTION_ORIGIN" in warnings
    assert "LOW_SAMPLE_SIZE" not in warnings

    broken = dict(receipt)
    del broken["canary_pass_rate"]
    with pytest.raises(ValueError, match="canary_pass_rate"):
        validate_receipt(broken)


def test_ato_l3_backfires_relative_to_l2():
    econ = WorkflowEconomics(
        monthly_tasks=50_000,
        amortization_months=12,
        business_value_per_success=18.0,
        incident_loss=350.0,
        reviewer_hourly_rate=65.0,
        hitl_minutes_per_prompt=2.5,
        fatigue_threshold=0.22,
        fatigue_penalty=0.40,
    )
    l1 = TierEconomics("L1", 35_000, 0.81, 0.06, 0.16, 0.0055, 0.95, 1.8)
    l2 = TierEconomics("L2", 65_000, 0.91, 0.14, 0.09, 0.0018, 0.98, 3.2)
    l3 = TierEconomics("L3", 150_000, 0.93, 0.78, 0.14, 0.0015, 0.97, 11.4)

    roi_l2 = compute_tier_roi(econ, l2, l1)
    roi_l3 = compute_tier_roi(econ, l3, l2)

    assert roi_l2["net_per_task"] > 0
    assert roi_l3["net_per_task"] < 0
    assert roi_l2["monthly_net"] > roi_l3["monthly_net"]


def test_runner_outputs_all_tiers_with_summary(tmp_path: Path):
    for tier in TIERS:
        doc = simulate_tier("insurance_siu_rings", tier, runs=50, seed=7, commit_sha="deadbeef")
        out = tmp_path / f"{tier}_report.json"
        out.write_text(json.dumps(doc), encoding="utf-8")
        loaded = json.loads(out.read_text(encoding="utf-8"))
        assert "LOW_SAMPLE_SIZE" in validate_receipt(loaded)
