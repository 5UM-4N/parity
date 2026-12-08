# Parity — Plan

## 1. The problem

Teams rewrite services all the time: Node → Python, Python → Go, monolith → new framework.
The hard part is not writing the new code. It is **proving the new code behaves the same**.

- Unit tests only check what someone thought to test.
- AI-written ports look right but break edge cases (error formats, null handling, sort order, rounding).
- Research shows LLM code translation often compiles but fails behaviour checks (see REFERENCES).

**Parity's answer:** use real traffic as the spec. If the new service gives the same answer as the
old one for every recorded request, it is a correct port — for the behaviour that actually matters.

Analogy: a translator who must prove the translation says *exactly* the same thing, by
asking both versions the same 1,000 questions and comparing every answer.

## 2. What makes it different from existing tools

| Tool | What it does | What it does not do |
|---|---|---|
| Diffy (Twitter) | Compares two live versions on the same traffic, filters noise | No porting, no agent, no state reset |
| GoReplay | Records + replays HTTP traffic | No comparison logic, no porting |
| Keploy | Records traffic, turns it into tests + DB mocks | Same-language regression tests, not cross-language ports |
| GitHub Scientist | Runs old + new code paths side by side in-process | Same language, same process only |
| Amazon Q Transform, AlphaTrans, research | AI code translation | Verify with existing tests, not real traffic |

**Parity = agent that ports + verifier that uses real traffic + loop until proven.**
The verifier is the product. The agent is replaceable.

## 3. Architecture

```
                 ┌────────────────────┐
  client traffic │  Recorder (Go)     │──► old service (Express)
  ─────────────► │  reverse proxy     │
                 └─────────┬──────────┘
                           │ request/response pairs + session id
                           ▼
                 ┌────────────────────┐
                 │  Postgres          │  recordings, runs, diffs, findings
                 └─────────┬──────────┘
                           │
   ┌───────────────────────┼────────────────────────┐
   ▼                       ▼                        ▼
┌─────────────┐   ┌─────────────────┐     ┌──────────────────┐
│ Agent (Py)  │   │ Replayer (Go)   │     │ Diff engine (Py) │
│ Claude tool │──►│ reset DB → send │────►│ normalise → diff │
│ use loop    │   │ to old + new    │     │ → classify       │
└──────┬──────┘   └─────────────────┘     └────────┬─────────┘
       │      writes code into                      │ mismatches
       ▼                                            │
┌─────────────┐                                     │
│ new service │◄────────────── agent fixes ◄────────┘
│ (FastAPI)   │
└─────────────┘

API (FastAPI) + job queue (Redis/RQ) + dashboard (Next.js) sit on top.
Everything runs in Docker. Each run = fresh containers.
```

### Components

| Component | Language | Job |
|---|---|---|
| `recorder/` | Go | Reverse proxy in front of the old service. Saves each request + response with timing and a session id. |
| `replayer/` | Go | Resets both DBs, sends recorded requests to old + new in the same order, saves both responses. |
| `differ/` | Python | Normalises responses (noise rules), compares, classifies each mismatch. |
| `agent/` | Python | Claude tool-use loop: read old code, write new code, run replay, read diffs, fix. |
| `api/` | Python (FastAPI) | Start runs, list results. Runs jobs through Redis/RQ. |
| `web/` | Next.js + TS | Parity %, per-endpoint status, side-by-side diff viewer, findings. |
| `targets/` | — | Apps we port. First: RealWorld Express backend. |
| `infra/` | Terraform | AWS deploy. |

## 4. The hard problems (and the plan for each)

These are the real engineering. Write each one up in `docs/decisions/` as you solve it.

### 4.1 Noise — "different but not wrong"
Timestamps, UUIDs, JWTs, header order, JSON key order, float formatting.
- **Plan:** Diffy's idea — replay each request to the **old service twice**. Fields that differ
  between two runs of the *same* code are noise. Ignore those automatically.
- Plus a small manual rules file (`parity.yaml`): ignore paths, sort arrays, compare as set.
- **Rule:** the agent may NOT edit noise rules. Only a human can. Otherwise it "cheats" to 100%.

### 4.2 State — requests depend on earlier requests
`POST /articles` then `GET /articles/slug` — the second only works after the first.
- **Plan:** record a **session id** per client. Replay sessions as ordered chains, never shuffled.
- Before each chain: reset both DBs with one truncate + reseed script (see decisions/002).
  Template-DB cloning was the first idea; it fights the app's open connection pool.
- Old and new must start from identical data, ids and timestamps included.

### 4.3 Generated values that flow between requests
Old service returns `id: 41`, new returns `id: 7`. The next request in the chain uses `41`.
- **Plan:** value mapping. When a response value is reused in a later request, the replayer
  rewrites it with the new service's value for that chain (like Keploy / Postman variables).
- Start simple: same DB snapshot + same sequence start → ids usually match. Add mapping only when needed.

### 4.4 Auth
JWTs contain time (`iat`) and are signed.
- **Plan:** same secret in both services; normalise token fields; or replay with tokens
  re-issued per chain by calling the login request first (it is in the recorded chain anyway).

### 4.5 External calls (email, payments, other APIs)
- **Plan:** out of scope for MVP. RealWorld has none. Later: route both services through a stub server.

### 4.6 Agent quality
- Port **one endpoint group at a time** (users → profiles → articles → comments → tags), not the whole app.
- Each loop: replay only that group, give the agent the top N mismatches with both responses + request.
- **Budget:** max iterations + max dollars per group. Stop and report if stuck.
- The agent can only touch `targets/<app>/new/`. It cannot touch recordings, rules or the differ.
- Log every agent step to Langfuse (tokens, cost, time).

### 4.7 Bugs in the *old* service
Sometimes the old behaviour is wrong (crash on empty input, wrong status code).
- **Plan:** a human can mark a mismatch as "accepted difference" with a reason.
  These go into `FINDINGS.md` — a real output teams care about.

## 5. Definition of "parity"

A request matches when, after normalisation:
1. Status code is equal
2. Selected headers are equal (`content-type`, custom headers — not `date`, `etag`, `x-powered-by`)
3. Body is equal (JSON deep-equal with rules; non-JSON byte-equal)

**Parity %** = matching requests / total requests. Reported per endpoint and overall.

## 6. Phases (8 weeks, ~20 h/week)

Logic of the order: **build the judge before the player.** If the verifier is wrong,
the agent learns wrong things. So the agent comes last.

| Week | Phase | Output |
|---|---|---|
| 1 | 0. Foundation | Design doc, repo layout, target app running in Docker, traffic generator |
| 2 | 1. Recorder | Go proxy saving request/response + session ids to Postgres |
| 3 | 2. Replayer + differ | Replay to two services, normalise, diff, parity % in the terminal |
| 4 | 3. State | DB snapshot/reset per chain, ordered sessions, value mapping if needed. **Hand-port 2 endpoints** to prove the harness works without AI |
| 5–6 | 4. Agent | Claude tool-use loop, group by group, budgets, Langfuse tracing |
| 7 | 5. Product | FastAPI + Redis jobs + Next.js dashboard with diff viewer |
| 8 | 6. Ship | Tests, CI, AWS deploy with Terraform, metrics, README, demo video |

### Milestone checks (do not move on until true)
- **End of week 3:** two identical copies of the Express app show 100% parity. (Proves no false alarms.)
- **End of week 4:** one deliberately broken copy shows the exact broken requests. (Proves it catches bugs.)
- **End of week 6:** agent reaches ≥95% on the full RealWorld API.
- **End of week 8:** live demo URL + video + README numbers.

## 7. Traffic source

Real traffic is not available for a demo app, so generate it honestly:
- The RealWorld project ships a **Postman/Newman API test collection** → run it through the recorder.
- Add a small Python script that simulates users (register, post, comment, follow, favorite)
  with random-but-seeded data, including bad inputs (missing fields, wrong token, long strings).
- Target: ~2,000 recorded requests across ~50 sessions.

## 8. Metrics to put in the README

| Metric | Why |
|---|---|
| Final parity % (overall + per endpoint) | The headline |
| Agent iterations to reach it | Shows the loop works |
| Cost ($) and time per endpoint group | Engineers care about cost |
| False-positive rate (identical copies) | Proves the verifier is trustworthy |
| Bugs caught in a deliberately broken port | Proves it catches real problems |
| Findings in the original app | The surprising, interesting part |
| Replay speed (requests/sec) | Go performance story |

## 9. Repo layout (as built)

```
parity/
├── engine/          Go — cmd/recorder (proxy), cmd/replayer, internal/{store,recorder,replayer}
├── parity/          Python package
│   ├── normalize.py, differ.py, noise.py, analyze.py   compare + learn noise + verdicts
│   ├── simulate.py  traffic generator (seeded user sessions)
│   ├── agent/       Claude loop, tools, workspace, guard, budget, trace
│   ├── api/         FastAPI + RQ job
│   └── cli.py       `parity` command
├── store/schema.sql recordings, requests, runs, replays, results
├── dashboard/       Next.js
├── targets/realworld/{old,new,reset.sql}
├── docker/, docker-compose.yml, infra/aws/
├── docs/            PLAN, CHECKLIST, REFERENCES, decisions/, OLD-SERVICE-NOTES
├── parity.yaml      target, endpoints, groups, compare + accept rules
└── .github/workflows/ci.yml
```

## 10. Risks

| Risk | Plan |
|---|---|
| Scope creep (supporting every framework) | One target only until week 8. Second target is a stretch. |
| Agent stuck in a loop | Iteration + cost budget, then hand-off to human with a report |
| Agent "cheats" (edits rules, hard-codes responses) | Sandbox write access to `new/` only; a check that fails if responses are hard-coded strings from recordings |
| Flaky replays | Fresh containers + DB clone per chain; run old twice to detect noise |
| Vibe-coding the project itself | You write recorder, replayer, differ by hand. AI only for review. You must explain every line. |
| API cost | Cache, small groups, top-N mismatches only, use a cheaper model for simple fixes |

## 11. Interview story (what this proves)

- **AI engineering:** agent with tools, budgets, evals (parity % *is* the eval), tracing, anti-cheat.
- **Backend:** HTTP internals, proxies, Postgres snapshots, queues.
- **Systems thinking:** determinism, state, noise — the same problems as distributed-systems testing.
- **Your story:** "I ported 6 libraries by hand at Jaseci (marked-jac 1658/1658 tests, docs-jac 117/117).
  I knew where ports break. So I built a tool that proves them."

## 12. Stretch (after week 8 only)

- Second target in another direction (FastAPI → Go, or Flask → Express)
- Shadow mode: run in production, mirror live traffic to the new service, no user impact
- GitHub Action: block a PR if parity drops
- gRPC support
