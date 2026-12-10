# Parity

**Port a backend to a new language and prove it behaves the same.**

AI can rewrite a service in another language in minutes. Nobody can trust the result.
Parity records real traffic from the old service, lets an agent write the new one,
replays the same traffic against both, and loops until every response matches.

```
record (Go proxy) → replay old twice (learn noise) → port (Claude agent)
      → replay new (Go) → diff (Python) → fix → repeat → 100%
```

**First target:** RealWorld "Conduit" API, Express + Prisma (Node.js) → FastAPI (Python).

## How it works

1. **Record.** A Go reverse proxy sits in front of the old service and stores every
   request and response in Postgres, grouped into ordered sessions.
2. **Baseline.** Replay the recording against the old service twice. Whatever differs
   between old and old is noise (timestamps, tokens). Parity learns it per endpoint and
   JSON path, and keeps a shape check: a noisy date must still be a date.
3. **Replay.** Before each session both databases are reset to the same seed, then the
   session is replayed in order. Ids and tokens produced along the way are mapped between
   old and new.
4. **Diff.** Each response is normalized and compared: status, headers, body. Every
   request gets a verdict: `match`, `mismatch`, `accepted` (a known, documented
   difference), `flaky` or `error`.
5. **Port.** A Claude agent works one endpoint group at a time. It can read old code,
   write new code, run the replay and read diffs. Writes that contain recorded test data
   are rejected, so it can't fake a match.

## Results so far

| | |
|---|---|
| Recording | 1,986 requests from seeded user sessions |
| Old vs itself (Milestone A) | **100%**, 0 false alarms |
| Deliberately broken copy (Milestone B) | exactly the mutated endpoints flagged |
| Full replay + diff | ~7 s per run |
| Hand-ported `users` + `profiles` | 100% on both groups |
| Claude agent ports tags, articles, favorites, comments | **$1.34** total |
| Whole API today | **100%**: 1,921 exact matches + 65 reviewed, accepted differences (old-service leaks and undefined order) |
| Local 8B model (free) | 0%, and it claimed 100%; Parity measured 0% anyway |

Full numbers: [docs/RESULTS.md](docs/RESULTS.md).

What the recording revealed about the **old** service ([FINDINGS.md](FINDINGS.md),
[docs/OLD-SERVICE-NOTES.md](docs/OLD-SERVICE-NOTES.md)):
- favorite/unfavorite responses include other users' **password hashes** (78 responses)
- Prisma errors with server file paths returned to clients as 500s
- raw JavaScript error messages echoed for bad request bodies

## Run it

Needs Postgres, Redis, Go 1.26, Node 22+, [uv](https://docs.astral.sh/uv/).

```
make setup                      # deps, fetch target, create DBs, store tables
make old                        # old service on :3101 (separate terminal)
uv run parity record --name rw1  # proxy on :3100, simulated users
uv run parity baseline --recording rw1
uv run parity replay --recording rw1 --start      # starts new on :3102
uv run parity report --run <id> --by groups
uv run parity mismatches --run <id> --group tags
uv run parity findings --recording rw1 --out FINDINGS.md
```

Dashboard:

```
make api       # :8077
make worker
cd dashboard && npm install && npm run dev        # :3200
```

Agent (spends API credits; `--local qwen3:8b` runs free on Ollama):

```
ant auth login   # or set ANTHROPIC_API_KEY
uv run parity agent --recording rw1 --group tags --max-usd 5
```

`docker compose up` runs the whole stack; `infra/aws` puts it on one EC2 host. Neither has
been tried yet.

## Layout

| path | what |
|---|---|
| `engine/` | Go recorder and replayer |
| `parity/` | Python: diff, noise, analysis, CLI, agent, API |
| `dashboard/` | Next.js: runs, parity per endpoint, trend, diff viewer |
| `targets/realworld/` | old app (fetched), new port, reset script |
| `docs/decisions/` | why noise is learned, how state is reset, how the agent is fenced |

## Stack

Go · Python · Claude API (tool use) · Postgres · Redis + RQ · FastAPI · Next.js ·
Docker · GitHub Actions · Terraform (AWS)
