# 002 — Truncate and reseed before every session

## Problem
A request's response depends on database state. If old and new start from different
data, every diff after the first write is meaningless.

## Options
1. `CREATE DATABASE ... TEMPLATE` per session — clean, but needs no open connections to the
   template and the app keeps its connection pool open to the DB it uses.
2. Transactions rolled back after each session — the app owns its connections, so we can't.
3. **Truncate + reseed with a fixed SQL script** — one `TRUNCATE ... RESTART IDENTITY` and a
   handful of inserts.

## Decision
Option 3. `targets/realworld/reset.sql` truncates all tables, restarts sequences and inserts
fixed rows with fixed ids and timestamps. The Go replayer runs it on both sides before each
session, over the simple query protocol so the multi-statement script runs in one round trip.

## Results
- Reset takes 12 ms median, 15 ms p95 (200 resets, local Postgres 16); a full 1,986-request
  replay takes ~6s.
- The script ends with `ANALYZE` so both DBs plan queries from the same statistics; without
  it, autovacuum timing changed the tie order of GET /api/tags. Adds <1 ms.
- Restarting identities means ids line up between old and new, so most id fields compare
  literally instead of being noise.
- Sessions run one at a time per side, so resets never race with another session.

## Cost
The reset script is per target and must be kept in step with migrations. Acceptable for one
target; a second target would need its own script.
