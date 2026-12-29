"""Single-source ROI math and receipt validation for tests and CLI parity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WorkflowEconomics:
    monthly_tasks: int
    amortization_months: int
    business_value_per_success: float
    incident_loss: float
    reviewer_hourly_rate: float
    hitl_minutes_per_prompt: float
    fatigue_threshold: float
    fatigue_penalty: float


@dataclass(frozen=True)
class TierEconomics:
    tier: str
    build_cost: float
    success_rate: float
    token_latency_cost: float
    hitl_per_task: float
    error_rate: float
    canary_pass_rate: float
    p95_seconds: float


def validate_receipt(doc: dict[str, Any]) -> list[str]:
    required = (
        "workflow_id",
        "tier",
        "run_count",
        "approval_prompt_count",
        "canary_pass_rate",
        "observed_error_rate",
        "latency_seconds",
    )
    missing = [k for k in required if k not in doc]
    if missing:
        raise ValueError(f"Missing required receipt fields: {', '.join(missing)}")
    if not isinstance(doc["run_count"], (int, float)) or doc["run_count"] <= 0:
        raise ValueError("run_count must be a positive number")
    if "p95" not in doc["latency_seconds"]:
        raise ValueError("latency_seconds.p95 is required")

    warnings: list[str] = []
    if doc["run_count"] < 100:
        warnings.append("LOW_SAMPLE_SIZE")
    if not doc.get("commit_sha") or doc["commit_sha"] == "uncommitted":
        warnings.append("MISSING_COMMIT_SHA")
    if doc.get("artifact_origin") != "PRODUCTION_TELEMETRY":
        warnings.append("NON_PRODUCTION_ORIGIN")
    return warnings


def compute_tier_roi(
    econ: WorkflowEconomics,
    current: TierEconomics,
    previous: TierEconomics | None,
) -> dict[str, float | None]:
    if previous is None:
        return {
            "delta_lift": None,
            "gross_per_task": None,
            "hitl_cost_per_task": None,
            "adj_error_rate": None,
            "error_loss_per_task": None,
            "build_per_task": None,
            "net_per_task": None,
            "monthly_net": None,
            "breakeven_delta_lift": None,
        }

    delta_lift = current.success_rate - previous.success_rate
    gross = delta_lift * econ.business_value_per_success
    hitl_cost = current.hitl_per_task * (econ.hitl_minutes_per_prompt / 60.0) * econ.reviewer_hourly_rate

    fatigue_excess = max(0.0, current.hitl_per_task - econ.fatigue_threshold)
    canary_gap = max(0.0, 1.0 - current.canary_pass_rate)
    adj_error = min(
        1.0,
        current.error_rate
        * (1.0 + fatigue_excess * econ.fatigue_penalty + canary_gap * 0.5 * econ.fatigue_penalty),
    )
    error_loss = adj_error * econ.incident_loss
    build_per_task = current.build_cost / (econ.monthly_tasks * econ.amortization_months)

    hurdle = current.token_latency_cost + hitl_cost + error_loss + build_per_task
    net_per_task = gross - hurdle
    monthly_net = net_per_task * econ.monthly_tasks
    breakeven_delta_lift = (hurdle / econ.business_value_per_success) if econ.business_value_per_success > 0 else None

    return {
        "delta_lift": round(delta_lift, 4),
        "gross_per_task": round(gross, 4),
        "hitl_cost_per_task": round(hitl_cost, 4),
        "adj_error_rate": round(adj_error, 5),
        "error_loss_per_task": round(error_loss, 4),
        "build_per_task": round(build_per_task, 4),
        "net_per_task": round(net_per_task, 4),
        "monthly_net": round(monthly_net, 2),
        "breakeven_delta_lift": round(breakeven_delta_lift, 4) if breakeven_delta_lift is not None else None,
    }
