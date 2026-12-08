# 001 — Learn noise from the old service, don't hand-write ignore lists

## Problem
Some fields change on every request even when nothing is wrong: timestamps, generated ids,
JWTs. If we compare them literally, parity is never 100%. If we let people ignore fields by
hand, the ignore list grows until it hides real bugs.

## Decision
Replay the recording against the **old service twice** (a baseline run). Any difference
between old and old is noise by definition. We record, per endpoint and JSON path, how it
varied:

| mode       | meaning                                   | how new is judged                 |
|------------|-------------------------------------------|-----------------------------------|
| `shape`    | value changes but keeps its shape         | new must have the same shape      |
| `type`     | value changes type                        | new may differ                    |
| `presence` | field sometimes missing                   | new may omit it                   |
| `order`    | array order changes                       | compared as a multiset            |

"Shape" is a small fingerprint (ISO date, uuid, int, jwt, ...). So a `createdAt` that is
noisy in old must still be an ISO date in new — `"yesterday"` would fail.

## Why not a hand list
- It is learned from evidence, so it can't be used to paper over a real difference.
- Shape checks keep a lot of signal that "ignore this path" would throw away.

## Escape hatch
Real, intended differences go in `parity.yaml` under `accept` with a written reason. They
are counted separately (`accepted`) so they stay visible in reports.
