# ROI Benchmarking Guide

This guide explains how to compare AI agent harnesses from **L0 to L3** using `workflows/generic_workflow.json` as the single source of truth and `docs/roi-calculator.html` for live what-if testing.

---

## 1. What Is "Fatigue" in the Real World?

Imagine a reviewer getting **100 "approve or reject?" pop-ups** before lunch. By pop-up #60, their eyes glaze over and they just click **Approve** to clear the queue.

In this calculator:
* **Healthy review:** A person actually checks the facts and catches bad AI output.
* **Fatigue (rubber-stamping):** Too many prompts in a row make reviewers skim or auto-approve, so mistakes slip through even if the AI's raw error rate looks low.

---

## 2. Baseline Ladder (`L0`–`L3`)

| Tier | What It Is | Trade-Off in Plain Terms |
| :--- | :--- | :--- |
| **L0: Deterministic Baseline** | Fixed rules, SQL, or form checks—no LLM. | Cheapest to run and easiest to audit, but struggles with messy inputs. |
| **L1: Single LLM + Schema** | One model call returning structured fields. | Quick to ship, but can still miss edge cases and create extra referrals. |
| **L2: Single Agent + Shield** | Tool-using agent backed by deterministic guardrails and checks. | Often the sweet spot: adds lift while keeping errors and review load contained. |
| **L3: Multi-Agent Harness** | Coordinated specialist agents working together. | Highest ceiling on hard cases, but only wins if lift beats compute, build payoff, and review fatigue. |

---

## 3. Every Calculator Parameter in Simple Language

### Top Settings (Rules for the Whole Workflow)

| Parameter | Simple Meaning | Real-World Example |
| :--- | :--- | :--- |
| **Workflow** | The job you are measuring. | Commercial underwriting triage or inbound call routing. |
| **Monthly Tasks** | How many jobs happen in a month. | 10,000 submissions/mo (Insurance) or 60,000 calls/mo (Voice Agents). |
| **Amortization (Mo)** | Months used to pay off the upfront build. | 12 months for standard budgets; 18 months for regulated/capital programs. |
| **Value / Success ($)** | Extra money made or saved for each *extra* job finished vs. the tier below. | $40 more margin per extra completed underwriting case. |
| **Incident Loss ($)** | Average hit when a bad output slips past checks. | $2,500 rework/complaint (Insurance) or $18,000 safety/permit hold (Oil & Gas). |
| **Reviewer ($/hr)** | Loaded hourly cost of the human checker (salary + benefits + overhead). | $75/hr for an underwriting/ops specialist. |
| **HITL Min / Prompt** | Average minutes a human spends on one approval pop-up. | 3 minutes to verify evidence and approve/reject. |
| **Fatigue Threshold** | Pop-ups per job before people start getting tired. | `0.25` = 1 approval prompt every 4 jobs. |
| **Fatigue Penalty** | How fast mistakes jump once reviewers hit fatigue or miss traps. | `0.35` = moderate jump in effective error rate. |

### Middle Table (Inputs for Each Tier: `L0`–`L3`)

| Column | Simple Meaning | Real-World Example |
| :--- | :--- | :--- |
| **Tier** | Complexity rung from rules (`L0`) to multi-agent (`L3`). | `L2: Single Agent + Shield`. |
| **Build ($)** | Upfront engineering, integration, and testing cost. | $55,000 to build and wire up the tier. |
| **Succ%** | Share of jobs that finish cleanly. | 86% of cases reach a usable outcome. |
| **Tok/Lat ($)** | Model API, retrieval, and compute cost per job. | $0.38 per task. |
| **p95(s)** | Slowest normal wait time (95% of jobs are faster; SLA context, not subtracted in dollars). | 5.8 seconds. |
| **HITL/T** | Average human approval pop-ups per job. | `0.18` (fewer than 1 in 5 cases). |
| **Err%** | Baseline defect rate before fatigue and trap penalties. | 0.9% raw error rate. |
| **Canary%** | Pass rate on hidden "trap" cases; low scores mean people are rubber-stamping. | 95% of traps caught. |

### Bottom Table (Calculated Outputs for Each Tier)

| Column | Simple Meaning | How to Read It |
| :--- | :--- | :--- |
| **dLift** | Extra `Succ%` gained over the tier right below it. | Shows whether moving up a rung actually unlocks more completed work. |
| **Gross** | Extra value earned per job from `dLift` before costs. | `dLift × Value / Success`. |
| **Tok/Lat** | Compute cost per job carried from the input table. | Direct AI/infrastructure cost. |
| **HITL** | Human approval cost per job. | `HITL/T × (HITL Min / 60) × Reviewer $/hr`. |
| **AdjErr%** | Error rate after fatigue and failed trap penalties (capped at 100%). | Reality check under reviewer load. |
| **ErrLoss** | Expected mistake cost per job. | `AdjErr% × Incident Loss`. |
| **Build/T** | Upfront build spread per job. | `Build ÷ (Monthly Tasks × Amortization)`. |
| **Net/Task** | Final profit/savings per job (`Gross` minus all costs). | Primary per-task score for picking a tier. |
| **Monthly** | `Net/Task × Monthly Tasks`. | Projected monthly net impact for budget sign-off. |

---

## 4. Multi-Domain Scenarios (`workflows/generic_workflow.json`)

All six presets live under `workflows` in `workflows/generic_workflow.json` so you can switch domains in `docs/roi-calculator.html` or extract one key for CLI runs without duplicating JSON files:

| Domain | Key | Monthly Tasks | Amort. | Value / Success | Incident Loss | Reviewer Rate | Business Story & Watch-Out |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **Insurance** | `insurance` | 10,000 | 12 mo | $40 | $2,500 | $75/hr | Underwriting triage; check whether `L2` beats `L1` once referral fatigue is priced. |
| **Banking** | `banking` | 30,000 | 12 mo | $32 | $1,800 | $70/hr | Credit & fraud disputes; balances turnaround SLAs against chargeback/error leakage. |
| **Voice Agents** | `voice_agents` | 60,000 | 12 mo | $18 | $350 | $45/hr | Inbound retention & routing; high volume amortizes build fast, but latency and transfers bite. |
| **Oil & Gas** | `oil_gas` | 4,000 | 18 mo | $120 | $18,000 | $110/hr | Permit & maintenance triage; small volume makes `L3` build heavy, and safety/error losses dominate. |
| **Car Financing** | `auto_finance` | 15,000 | 12 mo | $55 | $1,400 | $58/hr | Loan & buyer triage; rewards shields that keep approval speed high without sloppy errors. |
| **Healthcare / MedTech** | `healthcare_medtech` | 12,000 | 18 mo | $48 | $9,500 | $90/hr | Intake & DoctorBot triage; strict guardrails and canary checks protect against high-cost misses. |

---

## 5. Practical Decision Rules

1. **Watch `HITL/T` vs. Fatigue Threshold:** More referrals are not "safer" if they push reviewers past the threshold into rubber-stamping.
2. **Treat `Canary%` as a smoke detector:** Drops below `100%` warn that your review queue needs redesign before scaling.
3. **Replace guesses before `L3` sign-off:** Load a real stress-test `report.json` into `docs/roi-calculator.html` to ground the top tier's `Err%`, `HITL/T`, and `Canary%`.
