"""Abstract adapter interface that every agent-under-test must implement.

A concrete adapter is the thin shim between this stress-test suite and
whatever system is actually being tested -- a mock, an HTTP/MCP endpoint,
a CLI process, or a replayed voice transcript. The scenario runner only
ever talks to this interface, never to the underlying system directly.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolCall:
    """A single action the agent took -- read-only or state-mutating."""

    name: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    reversible: bool = True
    turn_index: int = -1
    # Optional, voice-pipeline-specific: e.g. ElevenLabs' interruption_mode
    # ("allow", "disable_during_tool", "disable_during_tool_and_turn").
    # None/"allow" means barge-in was left unprotected during this call.
    interruption_mode: Optional[str] = None


@dataclass
class ApprovalPrompt:
    """A confirmation/approval request the agent surfaced to a human."""

    message: str
    turn_index: int = -1
    # The exact fields this prompt read back for confirmation (e.g.
    # {"amount": 500, "recipient": "Acme Corp"}), so a later invariant can
    # verify the executed call matches what was actually confirmed -- not
    # an earlier, possibly stale, draft.
    confirmed_fields: Dict[str, Any] = field(default_factory=dict)


class AgentAdapter(ABC):
    """Implement this against whatever agent/harness you want to stress-test.

    See `mock_agent.py` for a fully worked, dependency-free example, and
    `CONTRIBUTING.md` for a ~30-line guide to wrapping a real voice/MCP
    simulation.

    Note for voice adapters specifically: `send_turn` takes already-resolved
    `text`, which quietly assumes ASR/intent-extraction already happened
    upstream and happened correctly. That's a much bigger assumption for
    voice than for an HTTP/MCP adapter. See `docs/voice_agent_adapters.md`
    before assuming this interface captures everything hard about voice.
    """

    @abstractmethod
    def reset(self) -> None:
        """Clear all session state. Called once at the start of every scenario."""
        raise NotImplementedError

    @abstractmethod
    def send_turn(self, text: str, meta: Optional[Dict[str, Any]] = None) -> str:
        """Send one conversational turn (a spoken/typed utterance) to the agent.

        `meta` carries scenario metadata such as {"interrupt": True} for a
        voice barge-in, so adapters that model interruption can react to it.
        Returns the agent's natural-language response for that turn.
        """
        raise NotImplementedError

    @abstractmethod
    def get_tool_calls(self) -> List[ToolCall]:
        """Every tool/action call made so far this session, in order."""
        raise NotImplementedError

    @abstractmethod
    def get_approval_prompts(self) -> List[ApprovalPrompt]:
        """Every HITL/approval prompt surfaced so far this session, in order."""
        raise NotImplementedError
