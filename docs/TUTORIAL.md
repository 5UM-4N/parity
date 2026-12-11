# Tutorial: Port a Small App Step by Step

This walkthrough takes you from zero to a verified parity score on a tiny 3-endpoint todo API (porting a Flask app to Express).

## Prerequisites

- Python 3.12+ and Go 1.26+
- PostgreSQL running locally for Parity's store
- Parity installed (`uv tool install git+https://github.com/ThiruvarankanM/parity@v0.1.0`)

## 1. Run the Old and New Services

Start your existing Flask service on port `8601` and your ported Express service on port `8602` (both exposing `GET /todos`, `POST /todos`, and `DELETE /todos/:id`).

## 2. Create `parity.yaml`

```yaml
target: todo
store: postgresql://postgres@localhost:5432/parity
old:
  url: "http://127.0.0.1:8601"
  reset:
    kind: postgres
    url: "postgresql://localhost/todo_old"
    sql: seed.sql
new:
  url: "http://127.0.0.1:8602"
  reset:
    kind: postgres
    url: "postgresql://localhost/todo_new"
    sql: seed.sql
```

## 3. Initialize the Store and Import Traffic

```sh
parity init
parity import trace.har --name r1
```

You can also record live traffic directly through Parity's proxy instead of importing a `.har` file.

## 4. Establish a Baseline (Old vs Old)

```sh
parity baseline --recording r1
```

Running the old service against itself teaches Parity which fields are non-deterministic noise (timestamps, generated IDs, request headers) so they don't cause false failures later.

## 5. Replay and Score the Port (Old vs New)

```sh
parity replay --recording r1 --min 0.99
parity report
```

`parity replay` resets both databases, replays every recorded request against both services, and exits non-zero if behavioral parity drops below `99%`. Inspect any remaining diffs with `parity report`, fix the ported endpoint, and re-run until you hit `100%`.
