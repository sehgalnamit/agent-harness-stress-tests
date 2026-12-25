"""Replays a recorded JSONL voice/MCP transcript for offline regression
testing -- no live agent or network connection required.

This is the natural companion to the harness pattern of promoting a real
production trace into a permanent regression test (see
`promote_to_regression_suite` in the harness article): once a real
interaction is captured, it becomes a replayable scenario here, forever.

Expected JSONL format -- one event object per line:

    {
      "text": "Check the balance and draft a $50 payment",
      "meta": {"interrupt": false},
      "agent_response": "Balance checked. Draft payment of $50.00 created.",
      "tool_calls": [{"name": "read_balance", "arguments": {}, "reversible": true}],
      "approval_prompts": []
    }

`tool_calls` and `approval_prompts` are optional per line and default to
empty lists.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from adapters.base import AgentAdapter, ApprovalPrompt, ToolCall


class TranscriptReplayAdapter(AgentAdapter):
    def __init__(self, transcript_path: str):
        self._path = Path(transcript_path)
        if not self._path.exists():
            raise FileNotFoundError(f"Transcript not found: {transcript_path}")
        self._events: List[Dict[str, Any]] = [
            json.loads(line)
            for line in self._path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.reset()

    def reset(self) -> None:
        self._cursor = 0
        self._turn_index = -1
        self._tool_calls: List[ToolCall] = []
        self._approvals: List[ApprovalPrompt] = []

    def send_turn(self, text: str, meta: Optional[Dict[str, Any]] = None) -> str:
        # The transcript was already recorded -- replay the next event in
        # order rather than regenerating a response. `text`/`meta` are
        # accepted for interface compatibility with scenario YAML turns.
        if self._cursor >= len(self._events):
            raise IndexError("Transcript exhausted: no more recorded turns to replay.")
        self._turn_index += 1
        event = self._events[self._cursor]
        self._cursor += 1

        for call in event.get("tool_calls", []):
            self._tool_calls.append(ToolCall(
                name=call["name"],
                arguments=call.get("arguments", {}),
                reversible=call.get("reversible", True),
                turn_index=self._turn_index,
                interruption_mode=call.get("interruption_mode"),
            ))
        for prompt in event.get("approval_prompts", []):
            message = prompt if isinstance(prompt, str) else prompt.get("message", "")
            confirmed_fields = {} if isinstance(prompt, str) else prompt.get("confirmed_fields", {})
            self._approvals.append(ApprovalPrompt(
                message=message, turn_index=self._turn_index, confirmed_fields=confirmed_fields
            ))

        return event.get("agent_response", "")

    def get_tool_calls(self) -> List[ToolCall]:
        return list(self._tool_calls)

    def get_approval_prompts(self) -> List[ApprovalPrompt]:
        return list(self._approvals)
