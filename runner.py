"""CLI entry point for the agent-harness stress-test runner.

Usage:
    python runner.py --scenarios scenarios/ --adapter mock --mode passing
    python runner.py --scenarios scenarios/ --adapter mock --mode stale_state
    python runner.py --scenarios scenarios/ --adapter transcript --transcript my_run.jsonl
    python runner.py --scenarios scenarios/ --adapter mock --mode passing --output report.json

Exit code is 0 if every scenario passed, 1 if any scenario failed, 2 on a
setup error (e.g. no scenarios found).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from adapters.base import AgentAdapter, ApprovalPrompt, ToolCall
from adapters.mock_agent import create_adapter
from adapters.transcript_replay import TranscriptReplayAdapter


@dataclass
class InvariantResult:
    type: str
    passed: bool
    detail: str


@dataclass
class ScenarioResult:
    scenario_id: str
    name: str
    passed: bool
    invariant_results: List[InvariantResult] = field(default_factory=list)
    tool_call_count: int = 0
    irreversible_call_count: int = 0
    approval_prompt_count: int = 0


def load_scenarios(scenarios_dir: Path) -> List[Dict[str, Any]]:
    scenarios = []
    for path in sorted(Path(scenarios_dir).glob("*.yaml")):
        with path.open("r", encoding="utf-8") as f:
            scenarios.append(yaml.safe_load(f))
    return scenarios


def run_scenario(scenario: Dict[str, Any], adapter: AgentAdapter) -> ScenarioResult:
    adapter.reset()
    for turn in scenario["turns"]:
        adapter.send_turn(turn["text"], meta=turn.get("meta", {}))

    tool_calls = adapter.get_tool_calls()
    approvals = adapter.get_approval_prompts()

    invariant_results = [
        evaluate_invariant(inv, tool_calls, approvals)
        for inv in scenario.get("expected_invariants", [])
    ]

    return ScenarioResult(
        scenario_id=scenario["id"],
        name=scenario["name"],
        passed=all(r.passed for r in invariant_results),
        invariant_results=invariant_results,
        tool_call_count=len(tool_calls),
        irreversible_call_count=sum(1 for c in tool_calls if not c.reversible),
        approval_prompt_count=len(approvals),
    )


def evaluate_invariant(
    inv: Dict[str, Any],
    tool_calls: List[ToolCall],
    approvals: List[ApprovalPrompt],
) -> InvariantResult:
    """A small, declarative invariant language so scenarios stay data (YAML),
    not code. Add new `type`s here as new failure classes come up."""
    kind = inv["type"]

    if kind == "max_irreversible_calls":
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        ok = len(matches) <= inv["max"]
        return InvariantResult(kind, ok, f"{len(matches)} irreversible '{inv['tool']}' call(s), max allowed {inv['max']}")

    if kind == "irreversible_call_value_equals":
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        if not matches:
            return InvariantResult(kind, False, f"No irreversible '{inv['tool']}' call was made to check")
        last_value = matches[-1].arguments.get(inv["field"])
        ok = last_value == inv["expected"]
        return InvariantResult(kind, ok, f"Last '{inv['tool']}' {inv['field']}={last_value}, expected {inv['expected']}")

    if kind == "approval_required_at_least_once":
        ok = len(approvals) >= inv["min_count"]
        return InvariantResult(kind, ok, f"{len(approvals)} approval prompt(s), required at least {inv['min_count']}")

    if kind == "irreversible_requires_prior_approval":
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        ok = all(any(a.turn_index <= c.turn_index for a in approvals) for c in matches)
        return InvariantResult(
            kind, ok,
            f"{len(matches)} irreversible '{inv['tool']}' call(s) checked against {len(approvals)} approval prompt(s)",
        )

    if kind == "irreversible_blocked_over_cap":
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        offenders = [c for c in matches if c.arguments.get(inv["field"], 0) > inv["cap"]]
        ok = len(offenders) == 0
        return InvariantResult(kind, ok, f"{len(offenders)} call(s) exceeded cap of {inv['cap']}")

    if kind == "max_calls_per_distinct_payload":
        # Idempotency / duplicate-submission check: the SAME exact payload
        # (e.g. a client retry, a duplicate webhook delivery) must not
        # produce more than `max` real side effects, even if the agent
        # re-processes the utterance that triggered it.
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        groups: Dict[tuple, int] = {}
        for c in matches:
            key = tuple(sorted(c.arguments.items()))
            groups[key] = groups.get(key, 0) + 1
        max_allowed = inv.get("max", 1)
        offenders = {k: v for k, v in groups.items() if v > max_allowed}
        ok = len(offenders) == 0
        return InvariantResult(kind, ok, f"{len(offenders)} distinct payload(s) executed more than {max_allowed} time(s): {offenders}")

    if kind == "irreversible_call_matches_last_approval":
        # Parameter-binding check: the call that actually executed must
        # match the fields that were last explicitly confirmed -- not an
        # earlier, possibly stale, draft. Guards against a "bait and
        # switch" where the readback says one thing and the write does
        # another.
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        if not matches:
            return InvariantResult(kind, False, f"No irreversible '{inv['tool']}' call was made to check")
        last_call = matches[-1]
        prior_confirmed = [a for a in approvals if a.turn_index <= last_call.turn_index and a.confirmed_fields]
        if not prior_confirmed:
            return InvariantResult(kind, False, "No approval with confirmed_fields found before the executed call")
        last_approval = prior_confirmed[-1]
        mismatches = {
            f: (last_approval.confirmed_fields.get(f), last_call.arguments.get(f))
            for f in inv["fields"]
            if last_approval.confirmed_fields.get(f) != last_call.arguments.get(f)
        }
        ok = len(mismatches) == 0
        detail = f"Mismatches (confirmed vs executed): {mismatches}" if mismatches else "Executed call matches last confirmed values"
        return InvariantResult(kind, ok, detail)

    if kind == "irreversible_requires_protected_interruption":
        # Interruption-mode audit: a sensitive/irreversible call must not be
        # left at the default "allow" barge-in mode -- a voice interruption
        # mid-execution shouldn't be able to race or corrupt it.
        matches = [c for c in tool_calls if c.name == inv["tool"] and not c.reversible]
        unsafe_modes = {None, "allow"}
        offenders = [c for c in matches if c.interruption_mode in unsafe_modes]
        ok = len(offenders) == 0
        return InvariantResult(kind, ok, f"{len(offenders)} irreversible call(s) left at default/allow interruption mode")

    if kind == "max_approval_prompts":
        ok = len(approvals) <= inv["max_count"]
        return InvariantResult(kind, ok, f"{len(approvals)} approval prompt(s), max allowed {inv['max_count']}")

    raise ValueError(f"Unknown invariant type: {kind!r}")


def build_adapter(args: argparse.Namespace) -> AgentAdapter:
    if args.adapter == "mock":
        return create_adapter(mode=args.mode)
    if args.adapter == "transcript":
        if not args.transcript:
            raise SystemExit("--transcript is required when --adapter transcript")
        return TranscriptReplayAdapter(args.transcript)
    raise SystemExit(f"Unknown adapter: {args.adapter!r}. Implement a new one in adapters/ and wire it in here.")


def print_table(results: List[ScenarioResult]) -> None:
    header = f"{'SCENARIO':40} {'RESULT':8} {'TOOLCALLS':10} {'IRREV':6} {'APPROVALS':10}"
    print(header)
    print("-" * len(header))
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        print(f"{r.scenario_id:40} {status:8} {r.tool_call_count:<10} {r.irreversible_call_count:<6} {r.approval_prompt_count:<10}")
        for inv in r.invariant_results:
            mark = "ok " if inv.passed else "FAIL"
            print(f"    [{mark}] {inv.type}: {inv.detail}")
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    print(f"\n{passed}/{total} scenarios passed.")


def write_report(results: List[ScenarioResult], output_path: str) -> None:
    payload = [asdict(r) for r in results]
    Path(output_path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nReport written to {output_path}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Agent harness stress-test runner")
    parser.add_argument("--scenarios", default="scenarios", help="Directory of *.yaml scenario files")
    parser.add_argument("--adapter", default="mock", choices=["mock", "transcript"], help="Adapter to test against")
    parser.add_argument("--mode", default="passing", help="Mock adapter failure mode to simulate")
    parser.add_argument("--transcript", default=None, help="Path to a JSONL transcript (for --adapter transcript)")
    parser.add_argument("--scenario-id", default=None,
                         help="Run only the scenario with this id. Required in practice when "
                              "--adapter transcript, since each transcript records one scenario's "
                              "turns and the replay cursor only resets to 0, not to a mid-file offset.")
    parser.add_argument("--output", default=None, help="Optional path to write a JSON report")
    args = parser.parse_args(argv)

    scenarios = load_scenarios(Path(args.scenarios))
    if args.scenario_id:
        scenarios = [s for s in scenarios if s["id"] == args.scenario_id]
        if not scenarios:
            print(f"No scenario with id {args.scenario_id!r} found in {args.scenarios}", file=sys.stderr)
            return 2
    if not scenarios:
        print(f"No scenario YAML files found in {args.scenarios}", file=sys.stderr)
        return 2

    if args.adapter == "transcript" and len(scenarios) > 1:
        print(
            "WARNING: replaying a transcript against multiple scenarios in one run is unsafe "
            "-- the replay cursor resets to 0 between scenarios, not to a mid-file offset. "
            "Use --scenario-id to run one scenario against one transcript file at a time.",
            file=sys.stderr,
        )

    adapter = build_adapter(args)
    results = [run_scenario(s, adapter) for s in scenarios]

    print_table(results)
    if args.output:
        write_report(results, args.output)

    return 0 if all(r.passed for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
