# Commercial ROI Benchmarking Guide (Levels 0–3)

This guide translates technical signals from `runner.py` (`report.json`) into commercial unit economics using the **Level 0–3 Baseline Ladder** and the **Net Value per Task** equation. It is workflow-agnostic: swap in any JSON config to model support, claims, underwriting, voice triage, or back-office ops.

> **Note:** Default numbers in `roi_calculator.py` and the web calculator are illustrative placeholders. Replace them with your own measured runs.

---

## 1. Net Value per Task & Fatigue Coupling

```text
Net Value per Task = (delta_success_lift * business_value) - (C_tokens_latency + C_HITL_review + E_error_incident_loss)
Amortized Build / Task = build_cost / (monthly_tasks * amortization_months)
Net Value (All-In) = Net Value per Task - Amortized Build / Task
