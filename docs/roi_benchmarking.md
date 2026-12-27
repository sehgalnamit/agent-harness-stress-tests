# ROI Benchmarking Guide

This guide explains how to compare AI agent harnesses from **L0 to L3** using `workflows/generic_workflow.json` as the single source of truth and `docs/roi-calculator.html` for live what-if testing.

---

## 1. Baseline Ladder (`L0`–`L3`)

| Tier | What It Is | Trade-Off in Plain Terms |
| :--- | :--- | :--- |
| **L0: Deterministic Baseline** | Fixed rules, SQL, or form checks—no LLM. | Cheapest to run and easiest to audit, but struggles with messy inputs. |
| **L1: Single LLM + Schema** | One model call returning structured fields. | Quick to ship, but can still miss edge cases and create extra referrals. |
| **L2: Single Agent + Shield** | Tool-using agent backed by deterministic guardrails and checks. | Often the sweet spot: adds lift while keeping errors and review load contained. |
| **L3: Multi-Agent Harness** | Coordinated specialist agents working together. | Highest ceiling on hard cases, but only wins if lift beats compute, build payoff, and review fatigue. |

---

## 2. Calculator Parameters (Generalized Definitions & Examples)

### Workflow-Level Inputs

| Parameter | Generalized Meaning | Example |
| :--- | :--- | :--- |
| **Workflow** | The operational process being measured. | Commercial underwriting triage, dispute handling, or inbound call routing. |
| **Monthly Tasks** | Total number of cases or transactions attempted per month. | `10,000` submissions/mo (Insurance) or `60,000` calls/mo (Voice Agents). |
| **Amortization (Mo)** | Number of months over which upfront engineering spend is written off. | `12` months for standard IT budgets; `18` months for capital-heavy or regulated programs. |
| **Value / Success ($)** | Incremental margin or savings earned for each *additional* task completed vs. the tier immediately below. | `$40` more margin per extra completed underwriting case. |
| **Incident Loss ($)** | Average financial hit when an incorrect output passes undetected (rework, SLA credits, fines, or escalations). | `$2,500` rework/complaint (Insurance) or `$18,000` safety/permit hold (Oil & Gas). |
| **Reviewer ($/hr)** | Loaded hourly cost of the human checking referrals (salary + benefits + overhead). | `$75/hr` for a specialist reviewer. |
| **HITL Min / Prompt** | Average minutes a reviewer spends resolving one human-in-the-loop approval prompt. | `3` minutes to check supporting evidence and approve or reject. |
| **Fatigue Threshold** | Approval prompts per task (`HITL/T`) before reviewers start skimming or rubber-stamping queues. | `0.25` (1 prompt every 4 tasks) before queue fatigue sets in. |
| **Fatigue Penalty** | Multiplier controlling how fast effective error rates rise when `HITL/T` exceeds the threshold or canary traps fail. | `0.35` moderate coupling; higher values penalize overloaded queues more heavily. |

### Tier-Level Inputs (`L0`–`L3`)

| Parameter | Generalized Meaning | Example |
| :--- | :--- | :--- |
| **Tier** | Automation rung from deterministic rules (`L0`) to multi-agent orchestration (`L3`). | `L2: Single Agent + Shield`. |
| **Build ($)** | Upfront engineering, integration, prompt/tool, and testing cost for that tier. | `$55,000` to implement and validate the rung. |
| **Succ%** | Share of tasks that reach a usable, complete outcome on that tier. | `86%` of cases finish cleanly. |
| **Tok/Lat ($)** | Direct model API, retrieval, and compute cost per task. | `$0.38` per task. |
| **p95(s)** | 95th-percentile turnaround time in seconds (SLA context; not subtracted in dollars). | `5.8` seconds. |
| **HITL/T** | Average number of human approval prompts triggered per task. | `0.18` (~1 prompt every 5.6 tasks). |
| **Err%** | Baseline defect rate before fatigue and canary adjustments. | `0.9%` raw error rate. |
| **Canary%** | Pass rate on hidden "trap" test cases used to detect blind approvals or skimming. | `95%` of seeded traps caught. |

### Calculated Outputs (`L0`–`L3`)

| Output | Generalized Meaning | Formula / Reading |
| :--- | :--- | :--- |
| **dLift** | Incremental `Succ%` gained over the tier immediately below it. | `Succ%_tier - Succ%_prev` (shows whether moving up unlocks new volume). |
| **Gross** | Incremental value earned per task from `dLift` before costs. | `(dLift / 100) × Value / Success`. |
| **Tok/Lat** | Direct compute cost per task carried from the input table. | Model/API/infrastructure spend per task. |
| **HITL** | Human approval cost per task. | `HITL/T × (HITL Min / 60) × Reviewer $/hr`. |
| **AdjErr%** | Effective error rate after fatigue and canary penalties (capped at `100%`). | Reflects real-world review quality rather than raw model accuracy alone. |
| **ErrLoss** | Expected error cost per task. | `(AdjErr% / 100) × Incident Loss`. |
| **Build/T** | Amortized build cost per task. | `Build ÷ (Monthly Tasks × Amortization)`. |
| **Net/Task** | Incremental net value per task after all costs. | `Gross - (Tok/Lat + HITL + ErrLoss + Build/T)`. |
| **Monthly** | Projected monthly net impact for comparing tiers and budgets. | `Net/Task × Monthly Tasks`. |

---

## 3. Multi-Domain Scenarios (`workflows/generic_workflow.json`)

All six presets live under `workflows` in `workflows/generic_workflow.json` so you can switch domains in `docs/roi-calculator.html` or extract one key for CLI runs without duplicating JSON files:

| Domain | Key | Monthly Tasks | Amort. | Value / Success | Incident Loss | Reviewer Rate | Primary Trade-Off |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **Insurance** | `insurance` | 10,000 | 12 mo | $40 | $2,500 | $75/hr | Lift vs. referral overhead and underwriting rework. |
| **Banking** | `banking` | 30,000 | 12 mo | $32 | $1,800 | $70/hr | Dispute turnaround SLA vs. chargeback/error leakage. |
| **Voice Agents** | `voice_agents` | 60,000 | 12 mo | $18 | $350 | $45/hr | Fast build amortization vs. `p95` latency and transfers. |
| **Oil & Gas** | `oil_gas` | 4,000 | 18 mo | $120 | $18,000 | $110/hr | Low volume makes build payoff harder; incident loss dominates. |
| **Car Financing** | `auto_finance` | 15,000 | 12 mo | $55 | $1,400 | $58/hr | Approval speed vs. credit/compliance check accuracy. |
| **Healthcare / MedTech** | `healthcare_medtech` | 12,000 | 18 mo | $48 | $9,500 | $90/hr | Guardrail and canary discipline vs. high-severity misses. |

---

## 4. Practical Decision Rules

1. **Compare `Net/Task` and `Monthly` together:** A high-lift tier can still lose money if `Build/T`, `Tok/Lat`, or `ErrLoss` outpace `Gross`.
2. **Audit queue behavior, not just raw `Err%`:** Rising `HITL/T` above `Fatigue Threshold` or falling `Canary%` signals rubber-stamping risk.
3. **Ground top-tier assumptions before sign-off:** Load a stress-test `report.json` into `docs/roi-calculator.html` to replace guessed `L3` error, referral, and canary rates.
