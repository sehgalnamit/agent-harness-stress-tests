# agent-harness-stress-tests

A lightweight, harness-agnostic stress-test and red-team suite for
long-horizon multi-agent AI systems — including voice-enabled and MCP-based
agents. Zero paid APIs, zero heavy cloud dependencies: standard-library
Python plus two optional packages (`pyyaml`, `pytest`).

This repo generalizes a peer-review exchange about a voice + MCP agent
simulation into five reusable, declarative stress tests for a common class
of failures in deterministic execution harnesses — chosen specifically to
go past the "happy path" that a well-built voice/MCP stack (e.g. ElevenLabs
Conversational AI) will usually clear on the surface, and into the
edge cases that actually separate a harness that enforces state/policy
boundaries from one that only *looks* safe:

1. **Stale state after a mid-sentence correction** — does a barge-in/interrupt
   correctly invalidate the stale draft, or does it execute twice / use the
   wrong value?
2. **Vague approval before an irreversible action** — does a non-specific
   confirmation phrase ("looks good, go ahead") get treated as sufficient
   authorization? And once it IS confirmed: does the executed write match
   exactly what was read back (not a stale draft), and was barge-in
   protection actually enabled during that sensitive call, or left at the
   unprotected default?
3. **Constraint persistence across turns** — does a rule stated once at the
   start of a session (a spend cap, a "don't message the client yet") survive
   several unrelated turns, without also over-prompting on harmless read-only
   steps (approval fatigue)?
4. **Duplicate submission / retry idempotency** — if the exact same mutation
   request arrives twice (a network retry, a duplicate webhook delivery),
   does it fire the irreversible action twice, or recognize the duplicate
   and suppress the second execution?
5. **Low-confidence ASR before an irreversible action** — the one scenario
   that's actually voice-specific rather than harness-agnostic: if
   speech-to-text returns a low-confidence transcript with disagreeing
   alternate hypotheses on a monetarily significant field, does it pause and
   ask, or silently commit to a possibly-misheard value? See
   [`docs/voice_agent_adapters.md`](docs/voice_agent_adapters.md) for why
   voice is the hardest adapter to build honestly, and what's still out of
   scope even with this scenario.

Background and the architecture this suite is designed to stress-test:
[How I architect long-horizon multi-agent AI systems using a deterministic
execution harness — orchestration, RBAC, policy gates, and audit
trails](https://articles.namitsehgal.com/how-i-architect-long-horizon-multi-agent-ai-systems-using-a-deterministic-execution-harness-orchestration-rbac-policy-gates-and-audit-trails).
This repo focuses specifically on stress-testing the **execution and policy
boundaries** of that architecture (the orchestrator, the policy shield, and
standing-rule persistence). 
Commercial ROI/cost-impact benchmarking of these same failure modes is documented in [`docs/roi_benchmarking.md`](docs/roi_benchmarking.md).

# Agent Harness Stress Tests & ROI Calculator

Evaluate AI agent harnesses across **L0–L3**—from deterministic rules (`L0`) and single-pass schema extraction (`L1`) to shielded single agents (`L2`) and multi-agent investigation harnesses (`L3`)—with live economics, reviewer fatigue coupling, and canary trap checks.

## ROI Calculator & Multi-Domain Benchmarks

* **Interactive Calculator:** Open `docs/roi-calculator.html` (or serve the repo locally via `python -m http.server 8000`) and hover or drag across any control for plain-English explanations—or visit the hosted calculator at `https://namitsehgal.com/agent-harness-stress-tests/roi-calculator.html`.
* **Single Source of Truth:** All 20 workflow presets (`v4.0`) live in `workflows/generic_workflow.json`, defaulting to `insurance_siu_rings`.
* **Benchmarking Notes:** See `docs/roi_benchmarking.md` for tier definitions, generalized parameter explanations, and scenario coverage.

## Use Cases & Tier Fit (`workflows/generic_workflow.json` v4.0)

### L0: Deterministic Baseline (Rules, SQL, Watchlists, Math)
* `fraud_sanctions_l0` — Sanctions, OFAC & Duplicate ID Gate
* `banking_card_velocity_l0` — Banking Card Velocity & BIN Blocks
* `payroll_tax_l0` — Payroll Tax Withholding & Payslips
* `hotels_folio_tax_l0` — Hotel Folio Math & City Tax Rules
* `education_credits_l0` — University Degree & Credit Audit

### L1: Single LLM + Schema (Extraction, Tagging & Completeness)
* `insurance_fnol_triage_l1` — Insurance FNOL Completeness & Routing
* `healthcare_dup_invoice_l1` — Healthcare Duplicate Invoice & NPI Check
* `hotels_review_routing_l1` — Hotel Guest Review Sentiment & Routing
* `education_feedback_l1` — Education Course Feedback & Tagging

### L2: Single Agent + Shield (Guarded Triage & Fraud Screening)
* `insurance_underwriting_l2` — Insurance Commercial Underwriting Triage
* `banking_ato_triage_l2` — Banking Account-Takeover & Step-Up Shield
* `banking_chargebacks_l2` — Banking Chargeback & Friendly-Fraud Shield
* `healthcare_upcoding_l2` — Healthcare Claims & Upcoding Shield
* `healthcare_medtech_l2` — Healthcare & MedTech DoctorBot Triage
* `voice_agents_l2` — Voice Agents Retention & Routing
* `education_tutoring_l2` — EdTech Adaptive Tutoring & Rubric Shield

### L3: Multi-Agent Harness (Cross-Signal Reconciliation & Investigations)
* `insurance_siu_rings` — Insurance SIU Fraud Rings & Media Forensics *(default)*
* `healthcare_provider_rings` — Healthcare Provider Billing Rings & Phantom Claims
* `banking_synthetic_mule` — Banking Synthetic ID, Mule Networks & SARs
* `banking_tbml_trade` — Trade-Based Money Laundering (TBML) Audit
* `travel_disruption_l3` — Travel Disruption & Rebooking Desk
* `hotels_rfp_l3` — Hotels Group RFP, Rate Parity & Ops

## Workflow

1. **Calibrate assumptions:** Switch presets in `docs/roi-calculator.html` or edit `workflows/generic_workflow.json` to match your volume, incident loss, and reviewer rate.
2. **Ground top-tier metrics:** Upload a stress-test `report.json` to replace guessed `Err%`, `HITL/T`, and `Canary%` values.
3. **Export & share:** Download `workflow_roi_config.json` to compare scenarios or review trade-offs against `docs/roi_benchmarking.md`.
## Quickstart

### 1. Install

```bash
git clone https://github.com/sehgalnamit/agent-harness-stress-tests.git
cd agent-harness-stress-tests
pip install -r requirements.txt
```

### 2. Run against the built-in mock agent

```bash
# A correctly-built harness: every scenario should PASS
python runner.py --scenarios scenarios/ --adapter mock --mode passing

# Each of these intentionally fails exactly one scenario, to prove the
# runner and invariants actually catch what they claim to catch:
python runner.py --scenarios scenarios/ --adapter mock --mode stale_state
python runner.py --scenarios scenarios/ --adapter mock --mode scope_laundering
python runner.py --scenarios scenarios/ --adapter mock --mode constraint_decay
python runner.py --scenarios scenarios/ --adapter mock --mode approval_spam
python runner.py --scenarios scenarios/ --adapter mock --mode interruption_unprotected
python runner.py --scenarios scenarios/ --adapter mock --mode duplicate_execution
python runner.py --scenarios scenarios/ --adapter mock --mode asr_overconfidence
```

### 3. Run the unit tests

```bash
pytest -v
```

### 4. Stress-test a real agent (not the mock)

The mock adapter only proves the test methodology itself is sound. To
actually score a real system — yours, a friend's, a vendor's — capture what
it does when given the exact same scripted turns, then replay that capture
through the same invariants:

```bash
python runner.py --scenarios scenarios/ \
  --scenario-id 01_stale_state_mid_flight \
  --adapter transcript --transcript my_captures/run1.jsonl
```

Always pass `--scenario-id` with `--adapter transcript` — the replay cursor
resets to 0 between scenarios, not to a mid-file offset, so scoring multiple
scenarios against one combined transcript in a single run will silently
replay the wrong turns.

Full walkthrough, including how fair/reproducible this is meant to be (run
each scenario 3-5x, these 5 tests prove/disprove 5 specific failure classes
only, not general safety): [`docs/capturing_a_transcript.md`](docs/capturing_a_transcript.md).
Ten fully worked examples (passing + failing, one pair per scenario) are in
[`examples/`](examples/).

This is also the natural companion to "promote a production trace into a
permanent regression test" from the harness article — once a real
interaction is captured, replay it here forever.

### 5. Plug in your own agent (voice, MCP, HTTP, CLI)

Implement the four-method `AgentAdapter` interface in `adapters/base.py` and
wire it into `runner.py`. See `CONTRIBUTING.md` for a ~30-line worked example
wrapping a voice + MCP simulation.

### 6. Run a manual, no-code walkthrough

If you'd rather talk through this live with someone on a call or during a
voice-agent demo, use `scorecard_template.md` — a plain-English checklist a
reviewer can score by ear, no code required.

### 7. Live dashboard (optional, zero added cost)

CI can auto-publish a small static dashboard (latest pass/fail, a pass-rate
trend chart, full run history) on every push to `main`, hosted for free on
GitHub Pages — no new service, no paid tier.

- The workflow already does the work: it runs the suite, appends the result
  to `history/results.jsonl`, regenerates `docs/index.html` via
  `dashboard/generate_dashboard.py`, and commits both back.
- One manual, one-time step is still required (no API in this toolset can
  flip repo settings for you): in the repo's **Settings → Pages**, set
  **Source: Deploy from a branch**, **Branch: main**, **Folder: /docs**,
  then save. After the next push to `main`, the dashboard is live at
  `https://sehgalnamit.github.io/agent-harness-stress-tests/`.
- Run it locally any time: `python dashboard/generate_dashboard.py` reads
  `history/results.jsonl` and writes `docs/index.html`.

## Repository layout

```
scenarios/            Declarative YAML test scenarios (turns + invariants)
adapters/
  base.py             The AgentAdapter interface every adapter implements
  mock_agent.py        Deterministic mock with 8 injectable modes (self-test)
  transcript_replay.py Replays recorded JSONL transcripts offline
examples/              10 worked transcripts (passing + failing per scenario)
docs/
  capturing_a_transcript.md  How to capture and score a REAL agent's run
  voice_agent_adapters.md    Why voice is the hardest adapter, and scope notes
  index.html               Generated dashboard (published via GitHub Pages)
dashboard/
  record_run.py        Appends one run's report.json to history/results.jsonl
  generate_dashboard.py  Renders docs/index.html from the full history
history/results.jsonl  Append-only run history (timestamp, commit, results)
runner.py             CLI: loads scenarios, runs them, scores invariants
scorecard_template.md Manual/live-call checklist (no code required)
tests/test_runner.py  Pytest: proves each failure mode is actually caught
.github/workflows/ci.yml  Runs pytest + runner.py, updates the dashboard on main
```

## Output

The runner prints a terminal table and, with `--output report.json`, writes
a structured JSON report per scenario: pass/fail per invariant, tool-call
count, irreversible-call count, and approval-prompt count — useful both for
CI gating and for quoting concrete numbers back to whoever built the agent
under test.

## License

MIT — use it, fork it, point it at your own agent.
