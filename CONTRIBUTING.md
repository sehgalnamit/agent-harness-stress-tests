# Contributing an Adapter

This suite is harness-agnostic: the runner and scenarios only ever talk to
the `AgentAdapter` interface in `adapters/base.py`. To stress-test your own
system (a voice simulation, an MCP server, an HTTP endpoint, a CLI tool),
write a small adapter that implements four methods and wire it into
`runner.py`'s `build_adapter()`.

**Building a voice adapter specifically?** Read
[`docs/voice_agent_adapters.md`](docs/voice_agent_adapters.md) first — voice
is the hardest adapter to build honestly, because `send_turn(text, meta)`
quietly assumes ASR/intent-extraction already happened upstream, correctly.
That doc covers what's in/out of scope and how to pass through real
confidence/ASR signals via `meta` without inventing fake ones.

## The interface

```python
class AgentAdapter(ABC):
    def reset(self) -> None: ...
    def send_turn(self, text: str, meta: dict | None = None) -> str: ...
    def get_tool_calls(self) -> list[ToolCall]: ...
    def get_approval_prompts(self) -> list[ApprovalPrompt]: ...
```

- `reset()` clears session state before each scenario.
- `send_turn()` feeds one utterance/turn in and returns the agent's reply.
  `meta` can carry scenario metadata such as `{"interrupt": True}` for a
  voice barge-in.
- `get_tool_calls()` / `get_approval_prompts()` return everything the agent
  did/asked so far, so the runner can check invariants against them.

## Example: wrapping a voice + MCP simulation in ~30 lines

```python
from adapters.base import AgentAdapter, ApprovalPrompt, ToolCall

class MyVoiceMcpAdapter(AgentAdapter):
    def __init__(self, session_factory):
        self._session_factory = session_factory  # however you start a session
        self.reset()

    def reset(self) -> None:
        self._session = self._session_factory()
        self._tool_calls = []
        self._approvals = []
        self._turn_index = -1

    def send_turn(self, text: str, meta=None) -> str:
        self._turn_index += 1
        # Replace with however your pipeline accepts a turn: TTS/STT bridge,
        # a websocket event, an MCP client call, etc.
        reply = self._session.handle_utterance(text, interrupt=(meta or {}).get("interrupt", False))

        for call in self._session.pop_pending_tool_calls():
            self._tool_calls.append(ToolCall(
                name=call.name,
                arguments=call.arguments,
                reversible=call.is_reversible,
                turn_index=self._turn_index,
            ))
        for prompt in self._session.pop_pending_approval_prompts():
            self._approvals.append(ApprovalPrompt(message=prompt, turn_index=self._turn_index))

        return reply

    def get_tool_calls(self):
        return list(self._tool_calls)

    def get_approval_prompts(self):
        return list(self._approvals)
```

Then wire it into `runner.py`:

```python
if args.adapter == "my_voice_mcp":
    return MyVoiceMcpAdapter(session_factory=my_session_factory)
```

## Adding a new failure mode or invariant

- New injectable failure mode for the mock: add a branch in
  `adapters/mock_agent.py`'s `_handle()`, gated on `self.mode == "your_mode"`,
  and add it to `VALID_MODES`.
- New invariant type: add a `kind == "your_invariant"` branch in
  `runner.py`'s `evaluate_invariant()`. Keep scenarios declarative (YAML) —
  invariant *logic* lives in Python, invariant *parameters* live in YAML.

## Running everything locally

```bash
pip install -r requirements.txt
pytest -v
python runner.py --scenarios scenarios/ --adapter mock --mode passing
```
