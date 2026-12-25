# Notes on adapters — why voice is the hardest one to build honestly

Every adapter in this repo, including the mock, implements
`send_turn(text: str, meta: dict)` — a turn arrives as **already-resolved
text**. That's a reasonable assumption for an HTTP/CLI/MCP adapter, where
intent genuinely does arrive as structured text or a tool call. It is a much
bigger assumption for a voice adapter, and it's worth being explicit about
exactly what gets skipped by making it.

## What's upstream of `text`, and why it's hard

By the time a turn's `text` reaches this interface, a real voice pipeline has
already made several probabilistic judgment calls that this suite doesn't
model at all:

- **ASR is not deterministic.** The same audio can transcribe differently
  run to run, especially on homophones and digits ("fifteen" vs "fifty",
  "to/too/two", "for/four"). A single `text` string hides whatever
  confidence or disagreement existed upstream.
- **Partial transcripts stream and get revised.** A barge-in doesn't happen
  at a clean sentence boundary — it happens mid-word, mid-partial-hypothesis.
  `meta.interrupt: true` (used in scenario 01) is a boolean stand-in for what
  is really a precise timestamp/offset into both the user's audio and the
  agent's TTS playback.
- **Intent re-binding is a dialogue-state problem, not a string-matching
  one.** The hard part of scenario 01 isn't "cancel the stale draft" in the
  abstract — it's deciding, from a noisy, partial, still-streaming
  transcript, whether "actually, make it $500, not $50" is a *correction* to
  the in-flight action or an unrelated new utterance. That decision happens
  upstream of anything a `text` string can represent.
- **Timing determines reversibility.** Whether a backend call is already
  irrevocably in flight when the user starts talking depends on exact
  timing against TTS playback and tool execution, not just "did they
  interrupt, yes/no."

## What this suite deliberately does and doesn't test

- **In scope:** once intent is resolved into a turn's `text` (however well
  or badly that resolution happened upstream), does the
  **execution/policy layer** behave correctly? This is the whole premise of
  scenarios 01-04 — they assert on orchestrator/policy-shield behavior,
  deliberately downstream of ASR.
- **Out of scope (so far):** whether the ASR/intent-extraction layer itself
  resolves ambiguous audio correctly. That's a genuinely different, and
  arguably harder, testing problem — it needs real audio, a real ASR model,
  and judgment calls about "was that transcription reasonable," not a clean
  deterministic invariant like the others.

## Closing part of the gap: scenario 05

Scenario `05_low_confidence_asr_before_irreversible` is a first step into
that gap, without requiring real audio or an ASR model. `meta` already
accepts an open dict per turn, so it's additive: two new optional fields,

```yaml
meta:
  asr_confidence: 0.42          # 0.0-1.0, however your pipeline defines it
  n_best:                       # alternate transcription hypotheses
    - "Send $15 to Acme Corp for the retainer"
    - "Send $50 to Acme Corp for the retainer"
```

The invariant is the same one used elsewhere
(`irreversible_requires_prior_approval`) — the point isn't a new kind of
check, it's that **low confidence + disagreeing alternates on a monetarily
significant field must force a pause**, the same way a vague confirmation
phrase must (scenario 02). A harness that always trusts the top ASR
hypothesis, confidence notwithstanding, fails this exactly the way one that
always trusts a vague "go ahead" fails scenario 02.

## If you want to go further: a real voice adapter

If you're wiring in an actual voice/MCP pipeline (see
`CONTRIBUTING.md`), the interface doesn't need to change — `meta` is open —
but a few additions make a `VoiceAdapter` meaningfully more honest than the
mock:

- Pass through whatever confidence/ASR signal your pipeline actually
  produces in `meta` (don't invent a number if your stack doesn't expose
  one — say so, that absence is itself a finding).
- If your pipeline exposes partial transcripts, consider logging the
  sequence of partials leading to the final one as `meta.partial_transcripts`
  — useful for debugging *why* an interrupt landed where it did, even if no
  invariant reads it yet.
- `meta.interrupt: true` (boolean) is a simplification. If your pipeline
  gives you an actual offset (ms into TTS playback, or a word/token index),
  pass it as `meta.interrupt_offset_ms` — not scored by any invariant today,
  but worth capturing so a future scenario can assert on "how late is too
  late" rather than just "did it interrupt."
- Don't try to fake ASR noise in a mock the way `mock_agent.py` fakes
  everything else. Confidence/n-best values should come from your real
  pipeline against real (or recorded) audio — a hand-authored "low
  confidence" number proves nothing about your actual ASR model.
