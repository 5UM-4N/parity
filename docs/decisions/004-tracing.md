# 004 — Agent traces as local JSONL, not Langfuse

## Problem
Every agent run needs a record of what it did: each model call (tokens, cost, stop reason)
and each tool call (name, input, result, error). That record is how cost per group is
measured and how a bad run (like the local model's false "100%") is explained afterwards.

## Options
1. Langfuse (hosted or self-hosted): nice UI, but one more service, an account or a
   container, and keys to manage, for a single user running a few agent sessions.
2. OpenTelemetry to some collector: same cost, more setup.
3. One JSONL file per run, written by the loop itself.

## Decision
Option 3. `parity/agent/trace.py` appends one JSON line per event to
`.parity/traces/agent-<time>.jsonl`: `start`, `model` (usd, running total, stop
reason, text), `tool` (name, args, result, error), `done`, `end`.

## Results
- Cost and steps per group in [RESULTS.md](../RESULTS.md) come straight from these files.
- No extra service, nothing to deploy, works offline with the local model.

## Cost
No UI: reading a run means `jq` or a text editor. If runs become frequent or shared, the
same events map one-to-one onto Langfuse spans, so switching later is a small change.
