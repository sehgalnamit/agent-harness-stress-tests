#!/usr/bin/env python3
"""Generic Level 0-3 ROI calculator with HITL fatigue coupling."""

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_CONFIG: Dict[str, Any] = {
    "workflow_name": "Generic Enterprise Workflow (Illustrative)",
    "monthly_tasks": 10000,
    "amortization_months": 12,
    "business_value_per_success": 40.0,
    "avg_error_incident_cost": 250.0,
    "reviewer_hourly_rate": 60.0,
    "avg_hitl_minutes": 2.0,
    "fatigue_threshold_prompts": 0.25,
    "fatigue_error_penalty": 0.35,
    "levels": [
        {"name": "L0: Deterministic Baseline", "build_cost": 5000, "success_rate": 0.62, "tokens_latency_cost": 0.01, "p95_latency_sec": 0.2, "hitl_prompts_per_task": 0.00, "error_rate": 0.005, "canary_pass_rate": 1.0},
        {"name": "L1: Single LLM + Schema", "build_cost": 15000, "success_rate": 0.80, "tokens_latency_cost": 0.08, "p95_latency_sec": 1.8, "hitl_prompts_per_task": 0.15, "error_rate": 0.030, "canary_pass_rate": 1.0},
        {"name": "L2: Single Agent + Shield", "build_cost": 45000, "success_rate": 0.89, "tokens_latency_cost": 0.35, "p95_latency_sec": 5.5, "hitl_prompts_per_task": 0.20, "error_rate": 0.006, "canary_pass_rate": 0.95},
        {"name": "L3: Multi-Agent Harness", "build_cost": 120000, "success_rate": 0.92, "tokens_latency_cost": 1.40, "p95_latency_sec": 14.0, "hitl_prompts_per_task": 0.35, "error_rate": 0.004, "canary_pass_rate": 0.90},
    ],
}


def load_report_overrides(report_path: Path) -> Dict[str, float]:
    data = json.loads(report_path.read_text(encoding="utf-8"))
    scenarios = data.get("scenarios", data if isinstance(data, list) else [])
    if not scenarios:
        return {}
    total = len(scenarios)
    failed = sum(1 for s in scenarios if not s.get("passed", False))
    avg_approvals = sum(s.get("approval_prompt_count", 0) for s in scenarios) / total
    out: Dict[str, float] = {
        "error_rate": failed / total,
        "hitl_prompts_per_task": avg_approvals,
    }
    canaries = [s["canary_passed"] for s in scenarios if isinstance(s.get("canary_passed"), bool)]
    if canaries:
        out["canary_pass_rate"] = sum(1 for v in canaries if v) / len(canaries)
    return out


def effective_error_rate(base_err: float, hitl: float, canary_pass: float, thresh: float, penalty: float) -> float:
    excess = max(0.0, hitl - thresh)
    canary_miss = max(0.0, 1.0 - canary_pass)
    return min(1.0, base_err * (1.0 + excess * penalty + canary_miss * 0.5 * penalty))


def evaluate_levels(config: Dict[str, Any], overrides: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
    tasks = max(1, int(config["monthly_tasks"]))
    months = max(1, int(config["amortization_months"]))
    biz = float(config["business_value_per_success"])
    err_cost = float(config["avg_error_incident_cost"])
    hitl_cost_per_prompt = (float(config["avg_hitl_minutes"]) / 60.0) * float(config["reviewer_hourly_rate"])
    thresh = float(config.get("fatigue_threshold_prompts", 0.25))
    penalty = float(config.get("fatigue_error_penalty", 0.35))

    rows: List[Dict[str, Any]] = []
    prev_success: Optional[float] = None
    levels = config["levels"]

    for i, lvl in enumerate(levels):
        err = float(lvl["error_rate"])
        hitl = float(lvl["hitl_prompts_per_task"])
        canary = float(lvl.get("canary_pass_rate", 1.0))
        if overrides and i == len(levels) - 1:
            err = overrides.get("error_rate", err)
            hitl = overrides.get("hitl_prompts_per_task", hitl)
            canary = overrides.get("canary_pass_rate", canary)

        adj_err = effective_error_rate(err, hitl, canary, thresh, penalty)
        build_t = float(lvl["build_cost"]) / (tasks * months)
        delta_lift = 0.0 if prev_success is None else float(lvl["success_rate"]) - prev_success
        gross = delta_lift * biz
        hitl_cost = hitl * hitl_cost_per_prompt
        err_loss = adj_err * err_cost
        net_task = gross - (float(lvl["tokens_latency_cost"]) + hitl_cost + err_loss + build_t)

        rows.append({
            "name": lvl["name"],
            "success": float(lvl["success_rate"]),
            "delta_lift": delta_lift,
            "gross": gross,
            "tok_lat": float(lvl["tokens_latency_cost"]),
            "hitl_cost": hitl_cost,
            "adj_err": adj_err,
            "err_loss": err_loss,
            "build_t": build_t,
            "net_task": net_task,
            "monthly_net": net_task * tasks,
        })
        prev_success = float(lvl["success_rate"])
    return rows


def print_table(name: str, rows: List[Dict[str, Any]]) -> None:
    print(f"\n=== ROI Benchmark: {name} ===\n")
    hdr = f"{'Level':<28} {'Succ%':>6} {'dLift':>7} {'Gross$':>7} {'Tok/Lat':>8} {'HITL$':>7} {'AdjErr%':>8} {'ErrLoss':>8} {'Build/T':>8} {'Net/Task':>9} {'Monthly$':>11}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(
            f"{r['name']:<28} {r['success']*100:>5.1f}% {r['delta_lift']*100:>+6.1f}% "
            f"${r['gross']:>6.2f} ${r['tok_lat']:>7.2f} ${r['hitl_cost']:>6.2f} "
            f"{r['adj_err']*100:>7.2f}% ${r['err_loss']:>7.2f} ${r['build_t']:>7.2f} "
            f"${r['net_task']:>+8.2f} ${r['monthly_net']:>+10,.0f}"
        )
    best = max(rows, key=lambda x: x["net_task"])
    print(f"\nWinner: {best['name']} (${best['net_task']:+.2f}/task)\n")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path)
    p.add_argument("--report", type=Path)
    args = p.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8")) if args.config else DEFAULT_CONFIG
    ov = load_report_overrides(args.report) if args.report else None
    print_table(cfg.get("workflow_name", "Custom Workflow"), evaluate_levels(cfg, ov))


if __name__ == "__main__":
    main()
