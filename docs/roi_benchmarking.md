# Commercial ROI Benchmarking Guide (Levels 0–3)

Generic calculator and rubric for comparing **Levels 0–3** across any enterprise workflow using `roi_calculator.py` and `docs/roi-calculator.html`.

## Formula & Fatigue Coupling

- Base equation: `Net Value per Task = (delta_success_lift * business_value) - (C_tokens_latency + C_HITL_review + E_error_incident_loss)`
- Amortized build: `Build / Task = build_cost / (monthly_tasks * amortization_months)`
- Fatigue adjustment: Once `approval_prompt_count` passes `fatigue_threshold_prompts`, reviewers risk rubber-stamping. `effective_error_rate` scales `error_rate` by `1 + excess_prompts * fatigue_error_penalty + canary_miss * 0.5 * fatigue_error_penalty` (clamped to `1.0`).

## Recommended `report.json` Fields

- `passed` (bool)
- `approval_prompt_count` (int/float)
- `canary_passed` (bool, optional for seeded trap prompts)
- `human_override_rate` (float, optional telemetry)

## Usage

```bash
python roi_calculator.py --config workflows/generic_workflow.json --report report.json
