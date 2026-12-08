# Parity

**Port a backend to a new language — and prove it behaves exactly the same.**

AI can rewrite a service in another language in minutes. Nobody can trust the result.
Parity records real traffic from the old service, lets an AI agent write the new one,
replays the same traffic against both, and loops until every response matches.

```
record (Go proxy) → port (Claude agent) → replay both (Go) → diff (Python) → fix → repeat → 100% parity
```

**First target:** RealWorld "Conduit" API — Express (Node.js) → FastAPI (Python).

## Status
Planning. See:
- [docs/PLAN.md](docs/PLAN.md) — architecture, phases, hard problems, decisions
- [docs/CHECKLIST.md](docs/CHECKLIST.md) — task-by-task progress
- [docs/REFERENCES.md](docs/REFERENCES.md) — prior art and reading list

## Stack
Python · Claude API (tool use) · Go · Postgres · Redis · Docker · FastAPI · Next.js · GitHub Actions · AWS · Terraform · Langfuse
