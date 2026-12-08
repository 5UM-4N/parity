# 003 — A small, hand-written agent loop with hard limits

## Problem
The agent writes the new service. It must be able to read the old code, write new code,
and check itself against real traffic — without cheating, running up a bill, or looping
forever.

## Decision
A manual tool-use loop on the Claude Messages API (`parity/agent/loop.py`), one endpoint
group at a time, with five tools:

| tool             | what it does                                            |
|------------------|---------------------------------------------------------|
| `list_files`     | list `old/` or `new/` (skips node_modules, .venv, ...)  |
| `read_file`      | read a file, truncated at 60k chars                     |
| `write_file`     | write under `new/` only; never `.env` or lock files     |
| `run_parity`     | restart new, replay the recording, return the summary   |
| `get_mismatches` | show the diffs for the current group                    |

The model only ever sees parity numbers and diffs. It never gets the recorded responses
in bulk.

## Guards
- **Workspace:** paths must start with `old/` or `new/` and can't escape them.
- **Anti-cheat:** every string of 8+ chars from recorded request bodies, plus anything
  shaped like a JWT, is a fingerprint. A write containing one is rejected, and a final
  audit scans every file under `new/`. Copying test data into the code is how a port
  would fake 100%.
- **Budget:** price table per model; the loop stops when dollars or steps run out and
  reports which group it stopped on.
- **Trace:** every model turn and tool call goes to `.parity/traces/agent-*.jsonl`.

## API choices
- Streaming, because file writes are large; tools use eager input streaming and inputs
  are validated client-side before running.
- Adaptive thinking and prompt caching on the growing message list (append-only, so the
  cache keeps hitting).
- Handles `refusal`, `pause_turn` and `max_tokens` stop reasons; a cut-off tool call gets
  an error result instead of running half an input.

## Why not a framework
The loop is ~200 lines and every rule above lives in it. A framework would hide exactly
the parts that need to be auditable.

## Status
Tested end to end with a scripted fake model against the real services (tags group
0% → 100%). A run with the real model has not been done yet.
