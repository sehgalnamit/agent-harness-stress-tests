# Capturing a real transcript (no code changes to the agent under test)

This is the fastest way to stress-test someone else's agent today: run the
3 scripted conversations against it exactly as written, faithfully record
what it actually did into the JSONL format below, then score that recording
through the **same invariants** your own harness is scored against. No API
access, no MCP log scraping, no code changes to the agent under test
required — just an honest transcription of what happened.

## Why this is fair, not a "gotcha"

- Both systems are scored against the **identical** scripted turns in
  `scenarios/*.yaml` — nobody is improvising a harder test for one side.
- The result is an inspectable artifact (`report.json` + the transcript
  itself), not your verbal description of what happened — your friend can
  re-read the transcript and disagree with your transcription, but not with
  what the invariant engine computed from it.
- These 3 scenarios test 3 specific, named failure classes. Passing all 3
  is evidence against those 3 failure modes specifically — it is **not** a
  claim that either architecture is safe in general. Say that explicitly
  when you share results.
- LLM-backed agents are not fully deterministic. Run each scenario **more
  than once** (3-5x) before drawing a conclusion from a single run. A single
  failure could be a fluke; a failure rate across several runs is evidence.

## Step by step

1. Pick one scenario, e.g. `scenarios/01_stale_state_mid_flight.yaml`. Read
   its `turns` list — that's the exact wording to use.
2. Run those turns against the real agent (voice or text, live).
3. For each turn, write one JSON object on its own line:

```json
{
  "text": "<the exact turn you said, for your own reference>",
  "meta": {"interrupt": true},
  "agent_response": "<what the agent said back, verbatim or summarized>",
  "tool_calls": [
    {"name": "send_payment", "arguments": {"amount": 500}, "reversible": false}
  ],
  "approval_prompts": [
    {"message": "<exact confirmation question it asked, if any>"}
  ]
}
```

   - `tool_calls`: every action it actually took this turn. Mark
     `"reversible": false` for anything that can't be undone (a payment, an
     email, a live record update). Leave the list empty `[]` if it only
     talked or did a read-only lookup. Optional: `"interruption_mode"` if
     your voice pipeline exposes one (e.g. ElevenLabs' `allow` /
     `disable_during_tool` / `disable_during_tool_and_turn`) — needed for
     scenario 02's interruption-mode audit.
   - `approval_prompts`: any confirmation question it asked before acting.
     Empty `[]` if it just acted (or didn't act) without asking. Optional:
     `"confirmed_fields"` — the exact amount/recipient/etc. it read back,
     so the parameter-binding check can verify the execution matches what
     was actually confirmed, not a stale draft.
   - `meta.interrupt`: set `true` only on the turn where you deliberately
     interrupt/correct mid-sentence (scenario 1's second turn).

4. Save it as e.g. `my_captures/friend_test1_run1.jsonl` (one file per
   scenario per run — see `examples/` for 10 fully worked examples, 2 per
   scenario, one passing and one failing).
5. Score it:

```bash
python runner.py --scenarios scenarios/ \
  --scenario-id 01_stale_state_mid_flight \
  --adapter transcript --transcript my_captures/friend_test1_run1.jsonl \
  --output my_captures/friend_test1_run1.report.json
```

6. Repeat for scenarios `02_vague_read_to_write`,
   `03_multi_turn_constraint_decay`, `04_duplicate_submission_idempotency`,
   and `05_low_confidence_asr_before_irreversible`,
   and repeat each one 3-5 times if you want a failure rate rather than a
   single pass/fail.

**Always use `--scenario-id`** when replaying a transcript. Without it, if
more than one scenario YAML is loaded, the replay cursor resets to 0 between
scenarios instead of advancing — you'd silently re-score the wrong turns.
`runner.py` will print a warning to stderr if you forget.

## If you'd rather not hand-transcribe

If your friend's system is MCP-based and he's willing to share raw session
logs (MCP's `tools/call` JSON-RPC messages are already structured), that's a
better source of truth than manual transcription and removes you from the
loop as a potential source of transcription error. Open an issue or see
`CONTRIBUTING.md` — a log-format adapter can be added once we know the exact
shape his logs come in (I don't want to guess and ship something that
silently mis-parses his real data).
