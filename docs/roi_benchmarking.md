# ROI Benchmarking Guide

This guide explains how to evaluate AI agent harnesses across **L0–L3** using `workflows/generic_workflow.json` (`v4.0`, 20 workflows) as the single source of truth and `roi-calculator.html` for interactive what-if testing.

---

## 1. Baseline Ladder (`L0`–`L3`)

| Tier | What It Is | When It Wins | Watch-Out |
| :--- | :--- | :--- | :--- |
| **L0: Deterministic Baseline** | Rules, SQL, watchlists, checksums, tax/folio math. | High-certainty rules where LLM variance adds zero value (e.g., sanctions/OFAC, card velocity, payroll tax, hotel folio math, degree audits). | Brittle on messy, unstructured, or multi-source evidence. |
| **L1: Single LLM + Schema** | One model call with structured output/routing. | Fast extraction, tagging, and completeness checks (e.g., FNOL triage, duplicate invoices, review routing, course feedback). | Silent edge-case errors and referral creep if over-extended. |
| **L2: Single Agent + Shield** | Tool-using agent paired with deterministic validators/policy shields. | Sweet spot for guarded decisions & fraud screening (e.g., underwriting, ATO/chargebacks, upcoding shields, DoctorBot triage, voice routing). | Can still stall on cross-entity investigations or bursty queues. |
| **L3: Multi-Agent Harness** | Coordinated specialist agents + critics/verifiers. | Complex multi-signal reconciliation & investigation packets (e.g., SIU rings, provider billing rings, synthetic ID/mule networks, TBML, travel disruption, hotel RFP ops). | Heavy build & compute; only justified when it contains error/fatigue costs or unlocks real multi-step lift. |

---

## 2. Calculator Parameters (Generalized Definitions & Examples)

### Workflow-Level Inputs

| Parameter | Generalized Meaning | Example |
| :--- | :--- | :--- |
| **Workflow** | Operational process being evaluated. | `Insurance SIU Fraud Rings & Media Forensics (L3)` |
| **Monthly Tasks** | Volume of cases/transactions attempted per month. | `120,000` sanctions checks vs. `6,500` TBML audits |
| **Amortization (Mo)** | Payback window for spreading upfront engineering cost. | `12` months standard; `18` months for regulated/audit-heavy programs |
| **Value / Success ($)** | Incremental margin or savings per *additional* completed task vs. the rung below. | `$240` per resolved SIU investigation case |
| **Incident Loss ($)** | Average cost when a bad output slips past checks (rework, chargebacks, fines, escalations). | `$1,200` claim leakage vs. `$3,200` TBML exposure |
| **Reviewer ($/hr)** | Loaded hourly cost of the human reviewer (salary + benefits + overhead). | `$95/hr` SIU specialist |
| **HITL Min / Prompt** | Average minutes spent resolving one human approval prompt. | `4.0` min to inspect evidence and decide |
| **Fatigue Threshold** | Approval prompts per task (`HITL/T`) before rubber-stamping risk rises. | `0.22` (~1 prompt every 4.5 tasks) |
| **Fatigue Penalty** | Multiplier scaling effective error when `HITL/T` exceeds threshold or canaries fail. | `0.40` moderate coupling |

### Tier-Level Inputs (`L0`–`L3`)

| Parameter | Generalized Meaning | Example |
| :--- | :--- | :--- |
| **Build ($)** | Upfront engineering, integration, guardrail, and test cost for the rung. | `$165,000` for an `L3` investigation harness |
| **Succ%** | Share of tasks reaching a usable outcome on that rung. | `89%` |
| **Tok/Lat ($)** | Direct model, retrieval, tool, and compute cost per task. | `$1.12` |
| **p95(s)** | 95th-percentile latency (SLA context; not subtracted in dollars). | `12.5s` |
| **HITL/T** | Average human approval prompts triggered per task. | `0.10` |
| **Err%** | Baseline error rate before fatigue and canary adjustments. | `0.15%` (`0.0015` in JSON) |
| **Canary%** | Pass rate on hidden "trap" cases; low scores flag skimming/rubber-stamping. | `98%` (`0.98` in JSON) |

### Calculated Outputs (`L0`–`L3`)

| Output | Generalized Meaning | How to Read It |
| :--- | :--- | :--- |
| **dLift** | Incremental `Succ%` over the previous tier (`L0` is baseline). | Checks whether moving up unlocks new throughput. |
| **Gross** | `(dLift / 100) × Value / Success`. | Top-line incremental value per task before costs. |
| **HITL** | `HITL/T × (HITL Min / 60) × Reviewer $/hr`. | Labor tax of human referrals. |
| **AdjErr%** | Error rate after fatigue and canary penalties (capped at `100%`). | Queue-aware error reality check. |
| **ErrLoss** | `(AdjErr% / 100) × Incident Loss`. | Expected mistake cost per task. |
| **Build/T** | `Build ÷ (Monthly Tasks × Amortization)`. | Amortized build burden per task. |
| **Net/Task** | `Gross - (Tok/Lat + HITL + ErrLoss + Build/T)`. | Primary per-task economic comparison metric. |
| **Monthly** | `Net/Task × Monthly Tasks`. | Projected monthly incremental net impact. |

---

## 3. Catalog Coverage (`workflows/generic_workflow.json` v4.0)

* **L0 (Rules / No-LLM Wins):** `fraud_sanctions_l0`, `banking_card_velocity_l0`, `payroll_tax_l0`, `hotels_folio_tax_l0`, `education_credits_l0`
* **L1 (Single LLM + Schema):** `insurance_fnol_triage_l1`, `healthcare_dup_invoice_l1`, `hotels_review_routing_l1`, `education_feedback_l1`
* **L2 (Single Agent + Shield):** `insurance_underwriting_l2`, `banking_ato_triage_l2`, `banking_chargebacks_l2`, `healthcare_upcoding_l2`, `healthcare_medtech_l2`, `voice_agents_l2`, `education_tutoring_l2`
* **L3 (Multi-Agent Harness):** `insurance_siu_rings` *(default)*, `healthcare_provider_rings`, `banking_synthetic_mule`, `banking_tbml_trade`, `travel_disruption_l3`, `hotels_rfp_l3`

---

## 4. Producer vs. Critic Rules for Fraud & Governance

1. **Calibration prevents "all-red" false negatives:** Pair `Err%` with the *actual* cost of an undetected mistake on that rung rather than worst-case catastrophic losses on raw triage errors.
2. **No "miracle L3" assumptions:** Verify `L3` against real stress-test `report.json` outputs—especially `HITL/T`, `Canary%`, and `p95`—before approving build spend.
3. **Alerts ≠ investigations; AI ≠ final adverse action:** In insurance, healthcare, and banking fraud, keep deterministic gates for hard blocks, use harnesses to assemble cited evidence, and preserve human sign-off and audit trails.
