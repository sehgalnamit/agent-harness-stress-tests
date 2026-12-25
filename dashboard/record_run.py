"""Appends one run's results to the dashboard history log.

Usage:
    python dashboard/record_run.py --report report.json --history history/results.jsonl --commit <sha> --mode passing

Each line in the history file is one JSON object: a timestamp, the commit
it was run at, the mock mode used, and the full per-scenario report.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Record a stress-test run into dashboard history")
    parser.add_argument("--report", required=True, help="Path to a report.json produced by runner.py --output")
    parser.add_argument("--history", required=True, help="Path to the JSONL history file to append to")
    parser.add_argument("--commit", default="local", help="Commit SHA (or any label) this run corresponds to")
    parser.add_argument("--mode", default="passing", help="Mock mode (or adapter label) this run used")
    args = parser.parse_args()

    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "commit": args.commit,
        "mode": args.mode,
        "results": report,
    }

    history_path = Path(args.history)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    print(f"Recorded run ({args.commit}, mode={args.mode}) to {history_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
