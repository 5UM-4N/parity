# Results

All numbers measured on 2026-12-11 on a MacBook (Apple M5, 16 GB), Postgres 16 local.
Recording `rw1`: 90 sessions, 1,986 requests against the RealWorld Express + Prisma API.

## Headline

| | |
|---|---|
| Whole API parity (final run #24) | **100%**: 1,921 exact matches + 65 accepted differences, 0 mismatches |
| Before accept rules (run #15) | 96.7% (1,921 match, 65 mismatch); Milestone C (≥95%) met |
| Groups at 100% | all six |
| Agent cost to port 4 groups | **$1.34** (Claude Opus 5.5) |
| Old vs itself (baseline) | 100%, 0 false alarms |
| Full replay + diff | ~6–7 s for 1,986 requests |
| DB reset per session | 12 ms median, 15 ms p95, 35 ms max (200 resets); `ANALYZE` adds <1 ms |
| Fresh recording `ci-check2` (30 sessions, 638 requests) | 99.8% (618 match, 19 accepted, 1 mismatch) |

## Test suites

| Suite | Result |
|---|---|
| Python `pytest` | 88 passed, 2 skipped by default; 90 passed with `PARITY_E2E=1` |
| End-to-end milestones (`PARITY_E2E=1`, real old service) | 2 passed: A (old vs itself 100%), B (mutant caught on exactly the mutated endpoints) |
| Python `ruff` | clean |
| Go `go vet` + `go test` (recorder, replayer, store) | 17 tests passed, 0 failed |
| Dashboard `tsc --noEmit` | clean |
| Dashboard Playwright (mock API, Chrome) | 2 passed: recording → run → diffs; findings page |

## Coverage

| Code | Statements covered |
|---|---|
| Python `parity/` | 86% (1,387 statements) |
| Go recorder | 87.5% |
| Go replayer | 90.7% |
| Go store | 66.7% |

Run with `make cov`.

## Parity over time

| Run | What changed | users | profiles | tags | articles | favorites | comments | Overall |
|---|---|---|---|---|---|---|---|---|
| 1 | baseline (old vs old) | 100 | 100 | 100 | 100 | 100 | 100 | 100% |
| 2 | hand-ported users + profiles | 100 | 100 | 0 | 0 | 0 | 0 | 24.8% |
| 3–6 | local model qwen3:8b on tags (2 tries) | 100 | 100 | 0 | 0 | 0 | 0 | 24.8% |
| 8 | Claude agent: tags | 100 | 100 | 92.2 | 0 | 0 | 0 | 30.1% |
| 10 | Claude agent: articles | 100 | 100 | 99.1 | 89.4 | 0 | 0 | 70.6% |
| 13 | Claude agent: favorites | 100 | 100 | 99.1 | 100 | 21.0 | 0 | 76.2% |
| 15 | Claude agent: comments | 100 | 100 | 99.1 | 100 | 21.0 | 100 | 96.7% |
| 24 | 4 human `accept` rules (below) | 100 | 100 | 100 | 100 | 100 | 100 | **100%** |

Porting a group often raised others: articles fixed most of tags (tags are created by
article writes), and favorites took articles from 89.4% to 100% (favorite counts).

## Agent runs

| Model | Group | Result | Cost | Steps | Time |
|---|---|---|---|---|---|
| qwen3:8b (local, free) | tags | 0% — broken code, claimed "100% match" | $0 | 14 | 2 min |
| qwen3:8b + thinking | tags | 0% — stopped after "I'll fix it now" | $0 | 6 | 5 min |
| Claude Opus 5.5 | tags | 92.2% | $0.20 | 8 | 1 min |
| Claude Opus 5.5 | articles | 89.4% (4/6 endpoints 100%) | $0.61 | 13 | 3 min |
| Claude Opus 5.5 | favorites | 21.0% (security leaks left out on purpose) | $0.26 | 9 | 1 min |
| Claude Opus 5.5 | comments | 100% | $0.27 | 7 | 1 min |

Every agent write passed the anti-cheat guard (no recorded test values in code). The local
model's false "100%" claim had no effect: Parity reports only the number it measures.

## Final run, per endpoint (run #15)

All endpoints are at 100% except:

| Endpoint | Parity | Why |
|---|---|---|
| POST /api/articles/:slug/favorite | 0% (59 miss) | old returns other users' **password hashes** in `favoritedBy`; new leaves them out. 5 of the 59 are a Prisma stack trace old returns for an unknown article. |
| DELETE /api/articles/:slug/favorite | 77.3% (5 miss) | same password-hash leak |
| GET /api/tags | 99.1% (1 miss) | tie order: tags with equal counts come back in a different order; old's query does not define one |

All 65 were deliberate or undefined behaviour in the old service, not porting bugs.

## Accepted differences (run #24)

A human reviewed each one and added an `accept` rule with a reason to `parity.yaml`. The
agent cannot edit that file. Accepted requests are counted separately, so they stay visible.

| Endpoint | Rule | Requests | Reason |
|---|---|---|---|
| POST /api/articles/:slug/favorite | missing `$.article.favoritedBy[*].password` | 54 | old leaks password hashes |
| DELETE /api/articles/:slug/favorite | missing `$.article.favoritedBy[*].password` | 5 | old leaks password hashes |
| POST /api/articles/:slug/favorite | value `$` | 5 | old returns a Prisma error with server paths; new returns "article not found" (both 500) |
| GET /api/tags | order `$.tags`, request #198 only | 1 | old has no tie-break for equal counts; the tag set must still match |

The first version of the tags rule accepted any tag order. The Milestone B test caught it:
a mutant that reverses the tag list passed. Fix: rules can name the exact reviewed
requests (`requests: [198]`), so a wrong ranking on any other request still fails. Tried
first and rejected: alphabetical tie-break (3 mismatches) and newest-first (0%).

## Second recording: tag order was not repeatable

A fresh 30-session recording (`ci-check`) scored 94.0%: GET /api/tags was 0%. All other
endpoints were 100%. The tag set always matched; only the order of tied tags differed.

Cause: Prisma's query orders by count only. For equal counts, the order depends on the
query plan, and the plan depends on table statistics. Autovacuum refreshes those at random
moments, sometimes while the DB is full of session data. Same query, same rows, different
plan, different tie order.

Fix: `reset.sql` ends with `ANALYZE` on the four tables, so both DBs always plan from the
same statistics (<1 ms per reset). Result on a new recording (`ci-check2`): tags 97.4%,
overall 99.8%; rw1 stays at 100%. The one remaining mismatch comes from ties created
mid-session by writes, where the old service's order is still not defined. CI therefore
gates fresh recordings at 98%, not 100%.

Also tried and rejected: copying Prisma's exact SQL into the new service (tags got worse:
18.3% on rw1), and forcing a generic or custom plan (no change).

## Findings in the old service

- favorite/unfavorite responses expose other users' password hashes and emails (78 responses)
- Prisma errors with server file paths and source returned to clients as 500s
- raw JavaScript error messages echoed for bad request bodies
- tag list order undefined when counts tie

## Official RealWorld API tests against the old service

CI builds the old service with `docker compose` and runs the official RealWorld Hurl suite
(spec commit `4248dbe`) against it: **0 of 13 files pass**. The 2024 app predates the current
spec, and the differences are deliberate or dated behaviour:
- articles and tags by non-demo users are hidden from lists (the app's "demo" filter)
- article lists still include `body` (newer spec removed it)
- errors are not in the spec's `{"errors": {"profile": ["not found"]}}` shape
- missing profile image is a placeholder URL instead of `null`
- some invalid input returns 201 instead of 422

Parity's target is the old service's real behaviour, not the spec, so this step is
informational (`continue-on-error`).

## Second target: Gotify (Go) vs a Jac port

Parity was pointed at [gotify/server](https://github.com/gotify/server) and a Jac port
of it ([gotify-jac](https://github.com/ThiruvarankanM/gotify-jac)), with no Postgres:
each side resets by restarting the service on an empty data folder (`reset_cmd`).
Setup lives in [targets/gotify](../targets/gotify).

| Run | Sides | Requests | Parity |
|---|---|---|---|
| 43 | Gotify vs Gotify (baseline) | 961 | 100% |
| 44 | Gotify vs Jac port | 961 | 67.4% (648 match, 313 mismatch) |

What the port gets wrong:
- **Token leak:** `GET /application`, `GET /client` and `PUT` on both return each
  item's secret `token`; Gotify hides it after creation (115 diffs).
- Missing `sortKey` on applications (154), extra `paging.next` on message lists (113).
- `content-type` header differs on 22 error responses; `/version` fields differ (expected).

Two Parity changes came out of this: command resets (any stack, no SQL) and the mapper
learning short tokens by field name (Gotify's 15-char tokens were too short to look
generated). Not covered: `/stream` WebSocket, rate limits, retention jobs.

## Bugs found in Parity itself

- `get_mismatches` returned "no mismatches" for an unknown endpoint name instead of an
  error — found when the local model used `/api/tags` instead of `GET /api/tags`. Fixed.

## Raw data

Logs and traces (not committed, `.parity/` is gitignored):
- `.parity/agent-*-claude.log`, `.parity/agent-tags*.log` — agent run output
- `.parity/traces/agent-*.jsonl` — every model call and tool call with cost
