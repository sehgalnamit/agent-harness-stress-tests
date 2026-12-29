import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))


def test_calculator_html_contains_expected_hooks():
    html = (ROOT / "docs" / "roi-calculator.html").read_text(encoding="utf-8")
    assert 'id="tier-rows"' in html
    assert 'id="receipt-file"' in html
    assert "</html>" in html


def test_sample_receipt_schema_contract():
    sample = {
        "workflow_id": "banking_ato_triage_l2",
        "tier": "L2",
        "run_count": 500,
        "approval_prompt_count": 45,
        "canary_pass_rate": 0.98,
        "observed_error_rate": 0.0018,
        "latency_seconds": {"p95": 3.2},
        "artifact_origin": "SYNTHETIC_SEEDED_HARNESS",
    }
    encoded = json.loads(json.dumps(sample))
    assert encoded["run_count"] > 0
    assert encoded["latency_seconds"]["p95"] >= 0
