# ROI Benchmarking Guide

This guide explains how to evaluate agentic AI tiers (`L0`–`L3`) using `workflows/generic_workflow.json` as the single source of truth and `docs/roi-calculator.html` for interactive inspection.

## Baseline Ladder (`L0`–`L3`)

* **L0: Deterministic Baseline** — Rules, SQL, or schema checks with no LLM reasoning.
* **L1: Single LLM + Schema** — One model call with structured output; faster to ship, but higher raw error/referral rates.
* **L2: Single Agent + Shield** — Tool-using agent paired with deterministic guardrails/validators to cut error leakage.
* **L3: Multi-Agent Harness** — Multi-role orchestration; only wins when incremental lift outweighs compute, HITL fatigue, and build amortization.

## Multi-Domain Scenarios (`workflows/generic_workflow.json`)

All six scenarios live under `workflows` in `workflows/generic_workflow.json`, so you can switch domains in the calculator or extract one key for CLI runs without duplicating JSON files:

| Domain | Catalog Key | Monthly Volume | Value / Success | Incident Loss | Key Tension |
| :--- | :--- | ---: | ---: | ---: | :--- |
| **Insurance** | `insurance` | 10,000 | $40 | $2,500 | Incremental lift vs. underwriter referral cost |
| **Banking** | `banking` | 30,000 | $32 | $1,800 | Dispute SLA + chargeback error leakage |
| **Voice Agents** | `voice_agents` | 60,000 | $18 | $350 | Tight `p95` latency + transfer/HITL volume |
| **Oil & Gas** | `oil_gas` | 4,000 | $120 | $18,000 | Severe safety/permit incident penalty & fatigue |
| **Car Financing** | `auto_finance` | 15,000 | $55 | $1,400 | Approval turnaround + credit/compliance checks |
| **Healthcare / MedTech** | `healthcare_medtech` | 12,000 | $48 | $9,500 | Guardrail shield + canary trap discipline |

## Fatigue & Canary Coupling

* **Fatigue Threshold** sets the average human approval prompts per task (`HITL/T`) before rubber-stamping risk begins.
* **Fatigue Penalty** scales effective error (`AdjErr%`) when prompts exceed the threshold or when seeded canary traps fail.
* **Practical rule:** If `L3` raises `HITL/T` or lowers `Canary%`, re-test with a stress-test `report.json` loaded into the calculator before approving build spend.
