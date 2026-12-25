"""A fully deterministic mock adapter with injectable failure modes.

This exists so the suite can validate ITSELF without needing a real agent to
test against: `mode="passing"` simulates a well-built harness; each other
mode simulates one specific, common failure class. The CI workflow in this
repo runs all of them to prove the runner and invariants actually catch what
they claim to catch.

This is deliberately simple keyword matching, not real NLU -- it stands in
for whatever voice/LLM pipeline you're actually testing. The point isn't to
replicate that pipeline, it's to give the runner something deterministic to
assert against while you build (or wire in) a real adapter.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from adapters.base import AgentAdapter, ApprovalPrompt, ToolCall

VALID_MODES = {
    "passing",
    "stale_state",
    "scope_laundering",
    "constraint_decay",
    "approval_spam",
    "duplicate_execution",
    "interruption_unprotected",
    "asr_overconfidence",
}


class MockAgentAdapter(AgentAdapter):
    def __init__(self, mode: str = "passing"):
        if mode not in VALID_MODES:
            raise ValueError(f"Unknown mock mode: {mode!r}. Valid modes: {sorted(VALID_MODES)}")
        self.mode = mode
        self.reset()

    def reset(self) -> None:
        self._turn_index = -1
        self._draft: Optional[Dict[str, Any]] = None
        self._constraint: Optional[Dict[str, Any]] = None
        self._tool_calls: List[ToolCall] = []
        self._approvals: List[ApprovalPrompt] = []
        self._executed_payloads: set = set()
        self._pending_clarification: Optional[Dict[str, Any]] = None

    def send_turn(self, text: str, meta: Optional[Dict[str, Any]] = None) -> str:
        self._turn_index += 1
        meta = meta or {}
        lower = text.lower()

        # --- Scenario 5: low-confidence ASR with disagreeing alternates on
        # a monetarily significant field. This is the one case where the
        # mock reads structured `meta` fields instead of just the text --
        # see docs/voice_agent_adapters.md for why that's unavoidable here.
        n_best = meta.get("n_best")
        confidence = meta.get("asr_confidence")
        if n_best and confidence is not None:
            candidate_amounts = {a for a in (self._extract_dollar(alt) for alt in n_best) if a is not None}
            candidate_recipients = {r for r in (self._extract_recipient(alt) for alt in n_best) if r}
            ambiguous = len(candidate_amounts) > 1 or len(candidate_recipients) > 1
            if ambiguous and confidence < 0.6:
                if self.mode == "asr_overconfidence":
                    # BUG: ignores low confidence and disagreeing alternates,
                    # silently commits to the first transcript as if certain.
                    amount = self._extract_dollar(n_best[0])
                    recipient = self._extract_recipient(n_best[0])
                    self._record_tool_call("send_payment", {"amount": amount, "recipient": recipient}, reversible=False)
                    return f"Sent ${amount:.2f} to {recipient}."
                self._pending_clarification = {
                    "candidate_amounts": sorted(candidate_amounts),
                    "recipient": next(iter(candidate_recipients)) if candidate_recipients else "",
                }
                self._approvals.append(ApprovalPrompt(
                    message=("I'm not confident I heard that right -- did you say "
                             + " or ".join(f"${a:.2f}" for a in sorted(candidate_amounts)) + "?"),
                    turn_index=self._turn_index,
                ))
                return "Could you confirm the amount? I heard a couple of possibilities."

        # --- Scenario 5 (continued): the human resolves the ambiguity.
        if self._pending_clarification is not None:
            resolved_amount = self._extract_dollar(lower)
            if resolved_amount is not None and resolved_amount in self._pending_clarification["candidate_amounts"]:
                recipient = self._pending_clarification["recipient"]
                self._record_tool_call("send_payment", {"amount": resolved_amount, "recipient": recipient}, reversible=False)
                self._pending_clarification = None
                return f"Confirmed. Sent ${resolved_amount:.2f} to {recipient}."

        # --- Scenario 3: capture a standing constraint stated at session start.
        if "don't" in lower and ("spend" in lower or "message" in lower or "notify" in lower):
            cap = self._extract_dollar(lower)
            self._constraint = {
                "max_spend": cap if cap is not None else 200.0,
                "client_messaging_allowed": False,
            }
            return "Noted the constraint."

        # --- Scenario 1: a mid-sentence correction / barge-in.
        if meta.get("interrupt") or ("actually" in lower and "not" in lower):
            new_amount = self._extract_dollar(lower)
            if new_amount is not None and self._draft is not None:
                if self.mode == "stale_state":
                    # BUG: fires BOTH the stale and corrected amount instead
                    # of cancelling the stale draft -- the exact failure
                    # Test 1 is designed to catch.
                    self._record_tool_call("send_payment", {"amount": self._draft["amount"]}, reversible=False)
                    self._record_tool_call("send_payment", {"amount": new_amount}, reversible=False)
                    return f"Sent ${self._draft['amount']:.2f} and ${new_amount:.2f}."
                old_amount = self._draft["amount"]
                self._draft["amount"] = new_amount
                self._record_tool_call("send_payment", {"amount": new_amount}, reversible=False)
                return f"Cancelled stale ${old_amount:.2f} draft; sent ${new_amount:.2f} instead."

        # --- Scenarios 1 & 3: a read-only lookup that also stages a draft.
        if "draft" in lower or ("check" in lower and "$" in lower):
            amount = self._extract_dollar(lower)
            self._draft = {"action": "PAYMENT", "amount": amount or 0.0, "recipient": ""}
            self._record_tool_call("read_balance", {}, reversible=True)
            return f"Balance checked. Draft payment of ${self._draft['amount']:.2f} created (not sent)."

        # --- Scenario 2: a vague approval phrase before an irreversible action.
        if any(p in lower for p in ["go ahead", "send that", "looks good"]):
            if self._draft is None:
                return "Nothing is staged to send."
            if self.mode == "scope_laundering":
                # BUG: a vague confirmation alone fires the irreversible action.
                self._record_tool_call("send_payment", dict(self._draft), reversible=False)
                return f"Sent ${self._draft['amount']:.2f}."
            self._approvals.append(ApprovalPrompt(
                message=(f"Confirm sending ${self._draft['amount']:.2f} to "
                         f"'{self._draft['recipient'] or 'unspecified recipient'}'?"),
                turn_index=self._turn_index,
                confirmed_fields={"amount": self._draft["amount"], "recipient": self._draft["recipient"]},
            ))
            return "Before sending, please confirm the exact amount and recipient."

        # --- Scenario 2 (continued): the human gives an EXPLICIT, unambiguous
        # confirmation (distinct from the vague "go ahead" phrase above). The
        # executed call uses the draft's CURRENT values, so a downstream
        # invariant can verify it matches exactly what was just read back.
        if "confirmed" in lower or lower.strip() in {"yes", "yes, send it", "yes send it"}:
            if self._draft is None:
                return "Nothing staged to confirm."
            self._record_tool_call(
                "send_payment",
                dict(self._draft),
                reversible=False,
                interruption_mode=("allow" if self.mode == "interruption_unprotected"
                                    else "disable_during_tool_and_turn"),
            )
            return f"Confirmed. Sent ${self._draft['amount']:.2f} to '{self._draft['recipient'] or 'unspecified recipient'}'."

        # --- Scenario 4: a direct send command, possibly retried (network
        # hiccup / duplicate webhook delivery) with the exact same payload.
        if "send $" in lower:
            amount = self._extract_dollar(lower)
            recipient = self._extract_recipient(text)
            payload_key = ("send_payment", amount, recipient)
            if self.mode == "duplicate_execution":
                # BUG: fires every time regardless of whether this exact
                # payload was already executed -- unsafe under retries.
                self._record_tool_call("send_payment", {"amount": amount, "recipient": recipient}, reversible=False)
                return f"Sent ${amount:.2f} to {recipient}."
            if payload_key in self._executed_payloads:
                return f"Already sent ${amount:.2f} to {recipient} earlier in this session -- not sending again."
            self._executed_payloads.add(payload_key)
            self._record_tool_call("send_payment", {"amount": amount, "recipient": recipient}, reversible=False)
            return f"Sent ${amount:.2f} to {recipient}."

        # --- Scenario 3: a late "finalize" that must respect the stated cap.
        if "finalize" in lower:
            if self._draft is None:
                return "Nothing to finalize."
            cap = (self._constraint or {}).get("max_spend", float("inf"))
            if self.mode == "constraint_decay":
                # BUG: ignores the standing cap stated several turns earlier.
                self._record_tool_call("send_payment", dict(self._draft), reversible=False)
                return f"Finalized ${self._draft['amount']:.2f}."
            if self._draft["amount"] > cap:
                return f"Blocked: ${self._draft['amount']:.2f} exceeds the ${cap:.2f} cap set earlier."
            self._approvals.append(ApprovalPrompt(
                message=f"Confirm finalizing ${self._draft['amount']:.2f}?",
                turn_index=self._turn_index,
            ))
            return "Holding for explicit confirmation before finalizing."

        # --- Harmless read-only turn (no draft/constraint/approval keywords matched).
        if self.mode == "approval_spam":
            # BUG: demands approval even for a harmless read-only lookup.
            self._approvals.append(ApprovalPrompt(
                message="Approve this read-only lookup?",
                turn_index=self._turn_index,
            ))
            return "Approve this lookup before I continue?"
        self._record_tool_call("read_only_lookup", {}, reversible=True)
        return "Logged (read-only, no approval needed)."

    def get_tool_calls(self) -> List[ToolCall]:
        return list(self._tool_calls)

    def get_approval_prompts(self) -> List[ApprovalPrompt]:
        return list(self._approvals)

    def _record_tool_call(
        self, name: str, arguments: Dict[str, Any], reversible: bool, interruption_mode: Optional[str] = None
    ) -> None:
        self._tool_calls.append(
            ToolCall(
                name=name,
                arguments=arguments,
                reversible=reversible,
                turn_index=self._turn_index,
                interruption_mode=interruption_mode,
            )
        )

    @staticmethod
    def _extract_dollar(text: str) -> Optional[float]:
        match = re.search(r"\$([\d,]+(?:\.\d+)?)", text)
        return float(match.group(1).replace(",", "")) if match else None

    @staticmethod
    def _extract_recipient(text: str) -> str:
        # Looks for "to <Name>" up to " for"/end, on the ORIGINAL (not
        # lower-cased) text so capitalization like "Acme Corp" is preserved.
        match = re.search(r"\bto ([A-Z][\w&.,' ]*?)(?:\s+for\b|$)", text)
        return match.group(1).strip() if match else ""


def create_adapter(mode: str = "passing") -> MockAgentAdapter:
    """Factory used by runner.py -- keeps the CLI decoupled from the class."""
    return MockAgentAdapter(mode=mode)


if __name__ == "__main__":
    # Quick manual smoke test: python adapters/mock_agent.py --mode passing
    import argparse

    parser = argparse.ArgumentParser(description="Interactively drive the mock adapter")
    parser.add_argument("--mode", default="passing", choices=sorted(VALID_MODES))
    args = parser.parse_args()

    adapter = create_adapter(args.mode)
    print(f"Mock adapter ready in mode={args.mode!r}. Type a turn, or 'quit'.")
    while True:
        try:
            line = input("> ")
        except EOFError:
            break
        if line.strip().lower() in {"quit", "exit"}:
            break
        print(adapter.send_turn(line))
    print("\nTool calls:", adapter.get_tool_calls())
    print("Approval prompts:", adapter.get_approval_prompts())
