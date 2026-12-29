#!/usr/bin/env python3
"""Deterministic L0-L3 benchmark runner that emits auditable run receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TIERS = ("L0", "L1", "L2", "L3")


@dataclass(frozen=True)
class TierProfile:
    base_success: float
    base_error: float
    canary_pass: float
    approval_rate: float
    override_rate: float
    timeout_rate: float
    retry_mean: float
    latency_mean_s: float
    latency_jitter_s: float
    token_cost_usd: float
    side_effect_risk: float


WORKFLOW_PROFILES: dict[str, dict[str, TierProfile]] = {
    "banking_ato_triage_l2": {
        "L0": TierProfile(0.72, 0.0080, 0.96, 0.18, 0.11, 0.004, 0.0, 0.12, 0.03, 0.01, 0.001),
        "L1": TierProfile(0.81, 0.0055, 0.95, 0.16, 0.09, 0.012, 0.3, 1.80, 0.35, 0.06, 0.002),
        "L2": TierProfile(0.91, 0.0018, 0.98, 0.09, 0.04, 0.015, 0.4, 3.20, 0.55, 0.14, 0.001),
        "L3": TierProfile(0.93, 0.0015, 0.97, 0.14, 0.07, 0.065, 1.9, 11.40, 2.40, 0.78, 0.003),
    },
    "insurance_siu_rings": {
        "L0": TierProfile(0.48, 0.0180, 0.88, 0.45, 0.24, 0.005, 0.0, 0.20, 0.04, 0.05, 0.002),
        "L1": TierProfile(0.61, 0.0110, 0.91, 0.36, 0.18, 0.018, 0.4, 2.40, 0.45, 0.18, 0.002),
        "L2": TierProfile(0.76, 0.0045, 0.95, 0.22, 0.10, 0.025, 0.7, 6.10, 1.10, 0.45, 0.001),
        "L3": TierProfile(0.89, 0.0015, 0.98, 0.10, 0.03, 0.040, 1.6, 12.50, 2.20, 1.12, 0.001),
    },
}


def git_commit_sha() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
        return out or "uncommitted"
    except Exception:
        return "uncommitted"


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 3)


def simulate_tier(workflow: str, tier: str, runs: int, seed: int, commit_sha: str) -> dict[str, Any]:
    profile = WORKFLOW_PROFILES[workflow][tier]
    digest = hashlib.sha256(f"{seed}:{workflow}:{tier}".encode()).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))

    latencies: list[float] = []
    successes = 0
    errors = 0
    approvals = 0
    overrides = 0
    timeouts = 0
    retries_total = 0
    irreversible_calls = 0
    tool_calls_total = 0
    abandonments = 0
    canary_total = max(1, runs // 5)
    canary_passed = 0

    tier_tools = {"L0": 1, "L1": 2, "L2": 4, "L3": 9}[tier]

    for _ in range(runs):
        retries = max(0, int(rng.gauss(profile.retry_mean, 0.6))) if profile.retry_mean > 0 else 0
        retries_total += retries
        tool_calls_total += tier_tools + retries

        lat = max(0.05, rng.gauss(profile.latency_mean_s * (1.0 + 0.12 * retries), profile.latency_jitter_s))
        latencies.append(lat)

        timed_out = rng.random() < profile.timeout_rate
        if timed_out:
            timeouts += 1
        if workflow == "banking_ato_triage_l2" and lat > 8.0 and rng.random() < 0.45:
            abandonments += 1

        prompted = rng.random() < profile.approval_rate
        if prompted:
            approvals += 1
            if rng.random() < profile.override_rate:
                overrides += 1

        if rng.random() < profile.side_effect_risk * 0.05:
            irreversible_calls += 1

        if not timed_out and rng.random() < profile.base_success:
            successes += 1
        if rng.random() < profile.base_error:
            errors += 1

    for _ in range(canary_total):
        if rng.random() < profile.canary_pass:
            canary_passed += 1

    invariant_pass_rate = round(
        max(0.0, 1.0 - (errors / max(1, runs)) - (irreversible_calls / max(1, runs))), 4
    )

    return {
        "schema_version": "1.0",
        "artifact_origin": "SYNTHETIC_SEEDED_HARNESS",
        "workflow_id": workflow,
        "tier": tier,
        "seed": seed,
        "commit_sha": commit_sha,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "run_count": runs,
        "completed_tasks": successes,
        "success_rate": round(successes / runs, 4),
        "observed_error_rate": round(errors / runs, 5),
        "invariant_pass_rate": invariant_pass_rate,
        "irreversible_call_count": irreversible_calls,
        "approval_prompt_count": approvals,
        "human_override_count": overrides,
        "override_rate": round(overrides / max(1, approvals), 4),
        "timeout_count": timeouts,
        "abandonment_count": abandonments,
        "retry_count": retries_total,
        "tool_call_count": tool_calls_total,
        "canary_trials": canary_total,
        "canary_passed": canary_passed,
        "canary_pass_rate": round(canary_passed / canary_total, 4),
        "latency_seconds": {
            "mean": round(statistics.mean(latencies), 3),
            "p50": percentile(latencies, 50),
            "p95": percentile(latencies, 95),
            "p99": percentile(latencies, 99),
        },
        "unit_compute_cost_usd": profile.token_cost_usd,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Emit per-tier L0-L3 run receipts.")
    parser.add_argument("--workflow", default="all", choices=["all", *WORKFLOW_PROFILES.keys()])
    parser.add_argument("--runs", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261227)
    parser.add_argument("--out-dir", type=Path, default=Path("artifacts/runs"))
    args = parser.parse_args()

    commit_sha = git_commit_sha()
    workflows = list(WORKFLOW_PROFILES.keys()) if args.workflow == "all" else [args.workflow]

    for wf in workflows:
        wf_dir = args.out_dir / wf
        wf_dir.mkdir(parents=True, exist_ok=True)
        summary: list[dict[str, Any]] = []
        for tier in TIERS:
            receipt = simulate_tier(wf, tier, args.runs, args.seed, commit_sha)
            (wf_dir / f"{tier}_report.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
            summary.append(
                {
                    "tier": tier,
                    "success_rate": receipt["success_rate"],
                    "observed_error_rate": receipt["observed_error_rate"],
                    "hitl_per_task": round(receipt["approval_prompt_count"] / receipt["run_count"], 4),
                    "canary_pass_rate": receipt["canary_pass_rate"],
                    "p95_s": receipt["latency_seconds"]["p95"],
                    "abandonment_rate": round(receipt["abandonment_count"] / receipt["run_count"], 4),
                    "irreversible_call_count": receipt["irreversible_call_count"],
                }
            )
        (wf_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {wf_dir} ({len(TIERS)} tier receipts + summary.json)")


if __name__ == "__main__":
    main()
