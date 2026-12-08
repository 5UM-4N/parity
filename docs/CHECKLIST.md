# Parity — Checklist

Rule: tick a box only when it works, has a test, and you can explain it without notes.

## Week 1 — Foundation
- [ ] Read Diffy blog + README, GoReplay README, Keploy docs (see REFERENCES)
- [ ] Write `docs/DESIGN.md` (1–2 pages): problem, parity definition, architecture, non-goals
- [x] Add target as git submodule: `gothinkster/node-express-realworld-example-app` (TS + Express + Prisma + Postgres), pin a commit — done as a pinned clone in `scripts/fetch-target.sh` instead
- [ ] `targets/realworld/old/` runs with `docker compose up` (app + its DB)
- [ ] Run the RealWorld Postman/Newman collection against it — all green
- [x] Repo layout + `.gitignore` + Makefile (`make up`, `make test`)
- [ ] GitHub Actions: lint + empty test job runs — workflow written, not yet run on GitHub

## Week 2 — Recorder (Go)
- [ ] Learn: Go `net/http`, `httputil.ReverseProxy`, goroutines basics
- [x] Proxy forwards everything to the old service, no change in behaviour
- [x] Save request (method, path, query, headers, body) + response (status, headers, body, latency)
- [x] Session id: from a header the traffic script sets (`X-Parity-Session`), fallback by auth token
- [x] Order number per session
- [x] Store in Postgres (schema + migration). Bodies as `bytea` or `jsonb`
- [x] Skip/limit huge bodies (config)
- [x] Unit tests with `httptest`
- [x] Traffic simulator script (Python): ~50 seeded sessions incl. bad inputs
- [x] Record ~2,000 requests. Check counts in SQL

## Week 3 — Replayer (Go) + Differ (Python)
- [x] Replayer sends one session in order to a target URL, saves responses with a run id
- [x] Run against two targets (old, new) — in order within a session (sessions run one by one; ~6s for 1,986 requests, so no concurrency yet)
- [x] Differ: JSON deep compare, status, chosen headers
- [x] Noise detection: replay old twice, mark fields that change as noise
- [x] `parity.yaml`: ignore paths, sort arrays, set-compare
- [x] Mismatch classes: status, missing field, extra field, value, type, order
- [x] CLI: `parity run --old ... --new ...` prints parity % per endpoint
- [x] **Milestone A:** two identical copies of the old app → 100%. Fix every false alarm.

## Week 4 — State
- [ ] Seed DB → save as Postgres template database — replaced by truncate + reseed (decisions/002)
- [x] Before each session: clone template for old and new (fast `CREATE DATABASE ... TEMPLATE`) — reset script runs per session instead
- [ ] Measure reset time; keep it under ~200 ms per session
- [x] Value mapping for ids/slugs reused later in a chain (only if needed)
- [x] Auth: same JWT secret; normalise token fields
- [x] **Hand-port** `users` + `profiles` endpoints to FastAPI yourself — no AI
- [x] **Milestone B:** a deliberately broken copy (change one status code, one field name) → exact requests flagged
- [x] Write `docs/decisions/001-noise.md`, `002-state-reset.md`

## Weeks 5–6 — Agent (Python + Claude)
- [x] Read Anthropic tool-use docs; build a minimal loop with 1 tool first
- [x] Tools: `list_files`, `read_file`, `write_file` (only under `new/`), `run_replay(group)`, `get_mismatches(n)`, `run_new_service_logs`
- [x] System prompt: target stack, rules, parity definition, no hard-coding
- [x] Group order: users → profiles → articles → comments → tags → favorites/feed
- [x] Budget per group: max iterations, max $; stop with report if hit
- [x] Anti-cheat check: fail if new code contains literal response bodies from recordings
- [ ] Langfuse tracing: tokens, cost, latency per step — local JSONL traces for now (`.parity/traces/`)
- [x] Save each iteration's parity % → chart later
- [x] `FINDINGS.md` generator: accepted differences + suspected old-service bugs
- [ ] **Milestone C:** ≥95% parity on the full API — needs a paid run with the real model
- [x] Write `docs/decisions/003-agent-loop.md`

## Week 7 — Product
- [x] FastAPI: `POST /runs`, `GET /runs/:id`, `GET /runs/:id/mismatches`
- [x] Redis + RQ worker runs record/replay/agent jobs
- [x] Next.js dashboard: runs list, parity % per endpoint, parity-over-iterations chart
- [x] Side-by-side diff viewer (request, old response, new response, highlighted fields)
- [ ] Findings page
- [ ] Playwright test for the main page

## Week 8 — Ship
- [ ] Test coverage: Go `go test`, Python `pytest` (unit + integration with real Postgres in Docker)
- [ ] CI: all tests + a small parity run on every PR
- [ ] Terraform: ECS Fargate, RDS Postgres, ElastiCache Redis (or Redis in a container), S3 for recordings — single EC2 + compose written in `infra/aws`, not applied
- [ ] Deployed demo URL (read-only results are fine; agent runs locally to control cost)
- [ ] README: problem, diagram, numbers table (see PLAN §8), how to run
- [ ] 2-minute demo video
- [ ] Blog post / LinkedIn post: "What I learned making an AI prove its own port"
- [ ] Pin repo on GitHub, add to CV

## Learning alongside (Track A)
- [ ] Postgres: indexes, EXPLAIN, transactions, template DBs
- [ ] Go basics (Tour of Go)
- [ ] Docker + Compose deeply
- [ ] Testing: pytest fixtures, Go table tests
- [ ] NeetCode: ~1 problem/day
