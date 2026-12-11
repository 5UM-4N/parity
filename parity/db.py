from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

# a wheel ships the schema inside the package; a checkout keeps it in store/
SCHEMA = next(p for p in (Path(__file__).resolve().parent / "schema.sql",
                          Path(__file__).resolve().parent.parent / "store" / "schema.sql")
              if p.exists())


def connect(url: str) -> psycopg.Connection:
    return psycopg.connect(url, row_factory=dict_row, autocommit=True)


def migrate(conn: psycopg.Connection):
    conn.execute(SCHEMA.read_text())


def recording_id(conn, name: str) -> int:
    row = conn.execute("SELECT id FROM recordings WHERE name = %s", (name,)).fetchone()
    if not row:
        raise LookupError(f"no recording named {name!r}")
    return row["id"]


def create_recording(conn, name: str, target: str) -> int:
    return conn.execute(
        "INSERT INTO recordings (name, target) VALUES (%s, %s) RETURNING id", (name, target)
    ).fetchone()["id"]


def save_exchanges(conn, recording: int, items: list[dict]):
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO requests (recording_id, session, seq, method, url, headers, body, "
            "status, resp_headers, resp_body) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [(recording, i["session"], i["seq"], i["method"], i["url"], Jsonb(i["headers"]),
              i["body"], i["status"], Jsonb(i["resp_headers"]), i["resp_body"]) for i in items],
        )


STATE_SEQ = 1_000_000


# adds a STATE step after each session; the replayer answers it by dumping the database
def add_state_steps(conn, recording: int) -> int:
    return conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, status) "
        "SELECT DISTINCT recording_id, session, %s, 'STATE', '/db', 200 FROM requests "
        "WHERE recording_id = %s ON CONFLICT DO NOTHING",
        (STATE_SEQ, recording),
    ).rowcount


def create_run(conn, recording: int, sides: list[str], label: str = "",
               baseline: int | None = None) -> int:
    return conn.execute(
        "INSERT INTO runs (recording_id, sides, label, baseline_run) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (recording, sides, label, baseline),
    ).fetchone()["id"]


def finish_run(conn, run: int, summary: dict, status: str = "done"):
    conn.execute(
        "UPDATE runs SET status = %s, summary = %s, finished_at = now() WHERE id = %s",
        (status, Jsonb(summary), run),
    )


def get_run(conn, run: int) -> dict:
    row = conn.execute("SELECT * FROM runs WHERE id = %s", (run,)).fetchone()
    if not row:
        raise LookupError(f"no run {run}")
    return row


def latest_baseline(conn, recording: int) -> int | None:
    row = conn.execute(
        "SELECT id FROM runs WHERE recording_id = %s AND status = 'done' "
        "AND 'old2' = ANY(sides) ORDER BY id DESC LIMIT 1",
        (recording,),
    ).fetchone()
    return row["id"] if row else None


def replays(conn, run: int, side: str) -> dict[int, dict]:
    rows = conn.execute(
        "SELECT request_id, status, headers, body, error FROM replays "
        "WHERE run_id = %s AND side = %s",
        (run, side),
    ).fetchall()
    return {r["request_id"]: r for r in rows}


def requests(conn, recording: int) -> list[dict]:
    return conn.execute(
        "SELECT id, session, seq, method, url, body FROM requests "
        "WHERE recording_id = %s ORDER BY session, seq",
        (recording,),
    ).fetchall()


def save_results(conn, run: int, rows: list[tuple]):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM results WHERE run_id = %s", (run,))
        cur.executemany(
            "INSERT INTO results (run_id, request_id, endpoint, grp, verdict, diffs) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [(run, rid, ep, grp, verdict, Jsonb(diffs)) for rid, ep, grp, verdict, diffs in rows],
        )


def request_bodies(conn, recording: int) -> list[bytes]:
    rows = conn.execute(
        "SELECT body FROM requests WHERE recording_id = %s AND body <> ''", (recording,)
    ).fetchall()
    return [bytes(r["body"]) for r in rows]


def mismatches(conn, run: int, endpoints: list[str] | None = None, group: str | None = None,
               limit: int = 10) -> list[dict]:
    sql = ("SELECT r.request_id, q.method, q.url, r.diffs FROM results r "
           "JOIN requests q ON q.id = r.request_id WHERE r.run_id = %s AND r.verdict = 'mismatch'")
    params: list = [run]
    if endpoints:
        sql += " AND r.endpoint = ANY(%s)"
        params.append(endpoints)
    if group:
        sql += " AND r.grp = %s"
        params.append(group)
    return conn.execute(sql + " ORDER BY r.request_id LIMIT %s", [*params, limit]).fetchall()


# each recording with its newest scored run against the new service
def list_recordings(conn) -> list[dict]:
    return conn.execute(
        "SELECT r.id, r.name, r.target, r.created_at, "
        "(SELECT count(*) FROM requests q WHERE q.recording_id = r.id) AS requests, "
        "l.id AS latest_run, (l.summary->>'parity')::float AS parity "
        "FROM recordings r LEFT JOIN LATERAL (SELECT id, summary FROM runs "
        "  WHERE recording_id = r.id AND 'new' = ANY(sides) AND summary ? 'parity' "
        "  ORDER BY id DESC LIMIT 1) l ON true "
        "ORDER BY r.target, r.id"
    ).fetchall()


def list_runs(conn, recording: int) -> list[dict]:
    return conn.execute(
        "SELECT id, label, sides, status, baseline_run, created_at, finished_at, "
        "(summary->>'parity')::float AS parity FROM runs "
        "WHERE recording_id = %s ORDER BY id",
        (recording,),
    ).fetchall()
