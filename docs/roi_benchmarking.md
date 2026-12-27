# ROI Benchmarking Guide

This guide documents how to evaluate agentic AI harnesses across **L0–L3** using `workflows/generic_workflow.json` as the single source of truth and `docs/roi-calculator.html` for live sensitivity analysis.

---

## 1. Baseline Ladder (`L0`–`L3`)

| Tier | What It Actually Is | Business Trade-Off |
| :--- | :--- | :--- |
| **L0: Deterministic Baseline** | Rules engines, SQL checks, regex, or form validation with no LLM reasoning. | Cheapest to run and easiest to audit, but brittle on unstructured inputs. |
| **L1: Single LLM + Schema** | One model call returning structured JSON/fields. | Fast to ship and lifts throughput, but prone to silent errors and extra referrals. |
| **L2: Single Agent + Shield** | Tool-using agent paired with deterministic validators, policy checks, and retrieval rules. | Often the sweet spot: captures most lift while containing error leakage. |
| **L3: Multi-Agent Harness** | Coordinated specialist agents (extractors, critics, orchestrators). | Highest ceiling on edge cases, but only pays off if lift beats compute, HITL fatigue, and build amortization. |

---

## 2. Calculator Parameter Dictionary (Plain Business Terms & Examples)

### Global Workflow Settings

| Parameter | Simple Business Meaning | Concrete Example |
| :--- | :--- | :--- |
| **Monthly Tasks** | How many cases the harness attempts each month. | **Insurance:** 10,000 submissions/mo. **Voice Agents:** 60,000 inbound calls/mo. |
| **Amortization (Mo)** | Payback window used to spread upfront engineering spend across monthly volume. | **12 months** for standard IT budgets; **18 months** for regulated/capital programs like Oil & Gas or MedTech. |
| **Value / Success ($)** | Incremental margin or savings earned for each *additional* task completed compared to the rung below. | **Car Financing ($55):** funded loan spread/origination fee lift. **Banking ($32):** faster dispute resolution & retained interchange. |
| **Incident Loss ($)** | Blended average cost of one bad output that slips past checks (rework + E&O + fines + churn). | **Oil & Gas ($18,000):** permit rework/safety hold. **Voice Agents ($350):** repeat call, credit, or supervisor escalation. |
| **Reviewer ($/hr)** | Loaded hourly cost of the human checking referrals (salary + benefits + overhead). | **Healthcare / MedTech ($90/hr):** clinical/compliance specialist. **Voice Agents ($45/hr):** QA/operations lead. |
| **HITL Min / Prompt** | Average minutes a reviewer spends resolving one approval prompt. | **Insurance (3.0 min):** checking loss runs & endorsements. **Voice Agents (1.5 min):** confirming disposition/callback. |
| **Fatigue Threshold** | Approval prompts per task (`HITL/T`) before reviewers start skimming or rubber-stamping. | **0.20** (1 prompt every 5 cases) in high-risk MedTech vs. **0.30** in lower-severity Voice routing. |
| **Fatigue Penalty** | How aggressively excess prompts or failed trap checks amplify effective error rates. | **0.55** in Oil & Gas where reviewer overload is dangerous; **0.30** in Voice routing. |

### Tier-Level Inputs (Per Rung)

| Parameter | Simple Business Meaning | Concrete Example |
| :--- | :--- | :--- |
| **Build ($)** | Upfront engineering, integration, prompt/tool, and validation cost to ship that rung. | **Healthcare / MedTech L2 ($88,000):** ontology grounding + safety shield rules. |
| **Succ%** | Share of tasks reaching a usable decision or package on that rung. | **Car Financing L2 (89%):** pre-approval packets complete without manual re-keying. |
| **Tok/Lat ($)** | Direct per-task model tokens, API, tool, and compute cost. | **Voice Agents L2 ($0.46):** ASR, LLM turns, retrieval, and TTS per call. |
| **p95(s)** | 95th-percentile turnaround time in seconds (SLA lens; not subtracted in dollars). | **Voice Agents L3 (4.8s):** risky for live turn-taking vs. **Oil & Gas L2 (6.5s)** for permit prep. |
| **HITL/T** | Average human approval prompts generated per task. | **Banking L1 (0.24):** ~1 in 4 disputes queued for analyst sign-off. |
| **Err%** | Baseline defect rate before fatigue and canary coupling. | **Insurance L1 (3.5%):** misclassified risk codes or missed exclusions. |
| **Canary%** | Pass rate on hidden "trap" cases; low scores expose rubber-stamping. | **Healthcare / MedTech L3 (89%):** reviewers missed 11% of seeded contraindication traps. |

### Calculated Outputs (Per Rung)

| Output | Simple Business Meaning | How to Read It |
| :--- | :--- | :--- |
| **dLift** | Extra `Succ%` gained over the tier immediately below (`L1 - L0`, etc.). | Tells you whether moving up a rung actually unlocks new volume. |
| **Gross** | Incremental top-line value per task (`dLift × Value / Success`). | Ceiling before engineering, compute, human review, and errors. |
| **HITL** | Human approval cost per task (`HITL/T × (HITL Min / 60) × Reviewer $/hr`). | Captures the hidden labor tax of over-referring. |
| **AdjErr%** | Error rate after fatigue and canary penalties (capped at 100%). | Reality check on how teams behave under volume. |
| **ErrLoss** | Expected error cost per task (`AdjErr% × Incident Loss`). | Often flips `L1` from "cheap" to "expensive" in high-severity domains. |
| **Build/T** | Amortized build cost per task (`Build ÷ (Monthly Tasks × Amortization)`). | Penalizes big `L3` bets on low-volume workflows. |
| **Net/Task** | `Gross - (Tok/Lat + HITL + ErrLoss + Build/T)`. | Primary per-task economic score for comparing rungs. |
| **Monthly** | `Net/Task × Monthly Tasks`. | Projected monthly incremental net impact for budget sign-off. |

---

## 3. Multi-Domain Scenarios (`workflows/generic_workflow.json`)

All six scenarios live under `workflows` in `workflows/generic_workflow.json`, so you can switch domains in `docs/roi-calculator.html` or pull one key for CLI runs without duplicating JSON files:

| Domain | Catalog Key | Monthly Tasks | Amort. | Value / Success | Incident Loss | Reviewer Rate | Business Story & Watch-Out |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **Insurance** | `insurance` | 10,000 | 12 mo | $40 | $2,500 | $75/hr | Commercial underwriting triage; watch whether `L2` beats `L1` once referral fatigue is priced. |
| **Banking** | `banking` | 30,000 | 12 mo | $32 | $1,800 | $70/hr | Credit & fraud dispute triage; balances SLA speed against chargeback/error leakage. |
| **Voice Agents** | `voice_agents` | 60,000 | 12 mo | $18 | $350 | $45/hr | Inbound retention & routing; high volume amortizes build fast, but `p95` latency and transfers bite. |
| **Oil & Gas** | `oil_gas` | 4,000 | 18 mo | $120 | $18,000 | $110/hr | Permit & maintenance triage; low volume makes `L3` build heavy, while incident loss punishes `Err%`. |
| **Car Financing** | `auto_finance` | 15,000 | 12 mo | $55 | $1,400 | $58/hr | Auto loan & buyer pre-approval triage; rewards clean `L2` shields that keep dealer turnaround fast. |
| **Healthcare / MedTech** | `healthcare_medtech` | 12,000 | 18 mo | $48 | $9,500 | $90/hr | Intake & DoctorBot triage; strict shield + canary discipline prevents high-severity misses. |

---

## 4. Fatigue & Canary Coupling Rules

1. **Above threshold = rubber-stamping risk:** When `HITL/T` exceeds `Fatigue Threshold`, the calculator multiplies `Err%` upward—modeling reviewers approving prompts just to clear the queue.
2. **Canary traps are an audit signal:** If `Canary%` falls below `100%`, an extra penalty applies even if raw `Err%` looks acceptable on paper.
3. **Before approving `L3` spend:** Load a real stress-test `report.json` into `docs/roi-calculator.html` to replace guessed top-tier `Err%`, `HITL/T`, and `Canary%` values.
