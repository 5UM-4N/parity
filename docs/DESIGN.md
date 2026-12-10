# Parity — Design

## Problem
Porting a service to another language is easy to start and hard to trust. Unit tests cover
what someone thought of; AI-written ports look right and break on edge cases (error bodies,
nulls, sort order). Parity uses **recorded real traffic as the spec**: if the new service
answers every recorded request the same way the old one did, the port is correct for the
behaviour that matters.

## What "parity" means
A request matches when, after normalisation:
1. the status code is equal,
2. selected headers are equal (`content-type`; not `date`, `etag`, `x-powered-by`),
3. the body is equal (JSON deep-equal with learned noise rules; other bodies byte-equal).

Each request gets one verdict: `match`, `mismatch`, `accepted` (a documented, intended
difference), `flaky` or `error`. **Parity %** = (match + accepted) / (match + accepted +
mismatch), per endpoint, per group and overall; flaky and errored requests are reported but
not scored.

## Architecture
```
client ─► Recorder (Go proxy) ─► old service          Postgres: recordings, runs, diffs
                │
                ▼
          sessions in Postgres
                │
 Agent (Py) ─► Replayer (Go): reset DBs, replay each session on old + new
     ▲                │
     │                ▼
     └──── Diff engine (Py): normalise → compare → verdicts → mismatches
```
- **Recorder** stores every request/response, grouped into ordered sessions.
- **Baseline** replays the recording against old twice; whatever differs is noise, learned
  per endpoint and JSON path with a shape check ([001](decisions/001-noise.md)).
- **Replayer** resets both databases with a fixed seed before each session and maps ids and
  tokens produced along the way ([002](decisions/002-state-reset.md)).
- **Agent** ports one endpoint group at a time with five tools and hard limits
  ([003](decisions/003-agent-loop.md)). It can write only under `new/`; writes containing
  recorded test values are rejected, and it cannot edit noise rules.
- **API + worker + dashboard** (FastAPI, Redis/RQ, Next.js) start runs and show results.

## Trust model
The verifier is the product; the agent is replaceable. The agent's own claims are never
used — only the parity number the verifier measures. This was tested with a small local
model (qwen3:8b), which wrote broken code and reported "100% match"; Parity recorded 0%.

## Non-goals
- External calls (email, payments): out of scope; RealWorld has none.
- Performance parity: only behaviour is compared, not latency.
- Proving correctness for traffic that was never recorded.
- Automatic noise-rule edits: only a human may add `accept` rules, with a reason.
