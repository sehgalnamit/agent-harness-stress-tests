"""Generates a static HTML dashboard from the JSONL run history.

Usage:
    python dashboard/generate_dashboard.py --history history/results.jsonl --output docs/index.html

Zero JS/CSS build step, zero local npm install: Chart.js is loaded from a
CDN only when the page is viewed (the HTML/data itself is fully static and
free to host on GitHub Pages). If the CDN is unreachable, the plain HTML
tables below the chart still work.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any, Dict, List

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>agent-harness-stress-tests dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #1a1a1a; }
  h1 { font-size: 1.4rem; }
  .meta { color: #666; font-size: 0.85rem; margin-bottom: 1.5rem; }
  table { border-collapse: collapse; width: 100%; margin-bottom: 2rem; font-size: 0.9rem; }
  th, td { border: 1px solid #ddd; padding: 6px 10px; text-align: left; }
  th { background: #f5f5f5; }
  .pass { color: #0a7a0a; font-weight: 600; }
  .fail { color: #b00020; font-weight: 600; }
  canvas { max-height: 280px; margin-bottom: 2rem; }
  code { background: #f5f5f5; padding: 1px 4px; border-radius: 3px; }
</style>
</head>
<body>
<h1>agent-harness-stress-tests &mdash; live results</h1>
<p class="meta">Last updated: __LAST_UPDATED__ &middot; __RUN_COUNT__ run(s) recorded &middot;
  <a href="https://github.com/sehgalnamit/agent-harness-stress-tests">source</a></p>

<h2>Latest run (__LATEST_COMMIT__, mode=__LATEST_MODE__)</h2>
__SUMMARY_TABLE__

<h2>Pass-rate trend</h2>
<canvas id="trendChart"></canvas>

<h2>Run history (newest first)</h2>
__HISTORY_TABLE__

<script>
const ctx = document.getElementById('trendChart');
if (ctx && window.Chart) {
  new Chart(ctx, {
    type: 'line',
    data: {
      labels: __CHART_LABELS__,
      datasets: [{
        label: 'Scenarios passed',
        data: __CHART_PASSED__,
        borderColor: '#0a7a0a',
        backgroundColor: 'rgba(10,122,10,0.1)',
        tension: 0.2,
      }, {
        label: 'Total scenarios',
        data: __CHART_TOTAL__,
        borderColor: '#999',
        borderDash: [4, 4],
        pointRadius: 0,
      }]
    },
    options: { scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } } }
  });
}
</script>
</body>
</html>
"""


def load_history(history_path: Path) -> List[Dict[str, Any]]:
    if not history_path.exists():
        return []
    entries = []
    for line in history_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
    return entries


def render_summary_table(results: List[Dict[str, Any]]) -> str:
    rows = []
    for r in results:
        status_class = "pass" if r["passed"] else "fail"
        status_text = "PASS" if r["passed"] else "FAIL"
        rows.append(
            f"<tr><td>{html.escape(r['scenario_id'])}</td>"
            f"<td class='{status_class}'>{status_text}</td>"
            f"<td>{r['tool_call_count']}</td>"
            f"<td>{r['irreversible_call_count']}</td>"
            f"<td>{r['approval_prompt_count']}</td></tr>"
        )
    return (
        "<table><tr><th>Scenario</th><th>Result</th><th>Tool calls</th>"
        "<th>Irreversible</th><th>Approvals</th></tr>" + "".join(rows) + "</table>"
    )


def render_history_table(entries: List[Dict[str, Any]]) -> str:
    rows = []
    for e in reversed(entries):
        passed = sum(1 for r in e["results"] if r["passed"])
        total = len(e["results"])
        status_class = "pass" if passed == total else "fail"
        rows.append(
            f"<tr><td>{html.escape(e['timestamp'])}</td>"
            f"<td><code>{html.escape(str(e['commit'])[:12])}</code></td>"
            f"<td>{html.escape(e['mode'])}</td>"
            f"<td class='{status_class}'>{passed}/{total}</td></tr>"
        )
    return (
        "<table><tr><th>Timestamp (UTC)</th><th>Commit</th><th>Mode</th><th>Passed</th></tr>"
        + "".join(rows) + "</table>"
    )


def generate(history_path: Path, output_path: Path) -> None:
    entries = load_history(history_path)

    if not entries:
        html_out = TEMPLATE
        html_out = html_out.replace("__LAST_UPDATED__", "never -- no runs recorded yet")
        html_out = html_out.replace("__RUN_COUNT__", "0")
        html_out = html_out.replace("__LATEST_COMMIT__", "n/a")
        html_out = html_out.replace("__LATEST_MODE__", "n/a")
        html_out = html_out.replace("__SUMMARY_TABLE__", "<p>No runs recorded yet.</p>")
        html_out = html_out.replace("__HISTORY_TABLE__", "<p>No runs recorded yet.</p>")
        html_out = html_out.replace("__CHART_LABELS__", "[]")
        html_out = html_out.replace("__CHART_PASSED__", "[]")
        html_out = html_out.replace("__CHART_TOTAL__", "[]")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html_out, encoding="utf-8")
        return

    latest = entries[-1]
    labels = [html.escape(str(e["commit"])[:7]) for e in entries]
    passed_series = [sum(1 for r in e["results"] if r["passed"]) for e in entries]
    total_series = [len(e["results"]) for e in entries]

    out = TEMPLATE
    out = out.replace("__LAST_UPDATED__", html.escape(latest["timestamp"]))
    out = out.replace("__RUN_COUNT__", str(len(entries)))
    out = out.replace("__LATEST_COMMIT__", html.escape(str(latest["commit"])[:12]))
    out = out.replace("__LATEST_MODE__", html.escape(latest["mode"]))
    out = out.replace("__SUMMARY_TABLE__", render_summary_table(latest["results"]))
    out = out.replace("__HISTORY_TABLE__", render_history_table(entries))
    out = out.replace("__CHART_LABELS__", json.dumps(labels))
    out = out.replace("__CHART_PASSED__", json.dumps(passed_series))
    out = out.replace("__CHART_TOTAL__", json.dumps(total_series))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(out, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a static dashboard from run history")
    parser.add_argument("--history", default="history/results.jsonl")
    parser.add_argument("--output", default="docs/index.html")
    args = parser.parse_args()

    generate(Path(args.history), Path(args.output))
    print(f"Dashboard written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
