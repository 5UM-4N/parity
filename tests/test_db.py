import pytest

from parity import db


def test_migrate_is_idempotent(conn):
    db.migrate(conn)


def test_recording_and_runs(conn):
    rec = db.create_recording(conn, "r1", "realworld")
    assert db.recording_id(conn, "r1") == rec
    with pytest.raises(LookupError):
        db.recording_id(conn, "nope")

    base = db.create_run(conn, rec, ["old", "old2"])
    assert db.latest_baseline(conn, rec) is None
    db.finish_run(conn, base, {"parity": 1.0})
    assert db.latest_baseline(conn, rec) == base

    cand = db.create_run(conn, rec, ["new"], baseline=base)
    assert db.get_run(conn, cand)["baseline_run"] == base
    assert db.latest_baseline(conn, rec) == base


def test_results_replaced(conn):
    rec = db.create_recording(conn, "r1", "realworld")
    rid = conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, status) "
        "VALUES (%s, 's1', 0, 'GET', '/api/tags', 200) RETURNING id", (rec,)
    ).fetchone()["id"]
    run = db.create_run(conn, rec, ["new"])
    db.save_results(conn, run, [(rid, "GET /api/tags", "tags", "mismatch", [{"kind": "value"}])])
    db.save_results(conn, run, [(rid, "GET /api/tags", "tags", "match", [])])
    rows = conn.execute("SELECT verdict FROM results WHERE run_id = %s", (run,)).fetchall()
    assert rows == [{"verdict": "match"}]
    assert [r["url"] for r in db.requests(conn, rec)] == ["/api/tags"]


def test_bodies_and_mismatches(conn):
    rec = db.create_recording(conn, "r1", "realworld")
    ids = [conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, body, status) "
        "VALUES (%s, 's1', %s, %s, %s, %s, 200) RETURNING id", (rec, i, m, u, b)
    ).fetchone()["id"] for i, (m, u, b) in enumerate([
        ("GET", "/api/tags", b""),
        ("POST", "/api/users", b'{"user": {}}'),
    ])]
    assert db.request_bodies(conn, rec) == [b'{"user": {}}']
    run = db.create_run(conn, rec, ["new"])
    db.save_results(conn, run, [
        (ids[0], "GET /api/tags", "tags", "mismatch", [{"kind": "order"}]),
        (ids[1], "POST /api/users", "users", "mismatch", [{"kind": "status"}]),
    ])
    assert len(db.mismatches(conn, run)) == 2
    assert [r["url"] for r in db.mismatches(conn, run, ["GET /api/tags"])] == ["/api/tags"]
    assert [r["url"] for r in db.mismatches(conn, run, group="users")] == ["/api/users"]
    assert len(db.mismatches(conn, run, limit=1)) == 1


def test_listings(conn):
    rec = db.create_recording(conn, "r1", "realworld")
    conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, status) "
        "VALUES (%s, 's1', 0, 'GET', '/api/tags', 200)", (rec,)
    )
    db.create_recording(conn, "r2", "realworld")
    assert [(r["name"], r["requests"]) for r in db.list_recordings(conn)] == [("r1", 1), ("r2", 0)]
    run = db.create_run(conn, rec, ["old", "old2"], label="baseline")
    db.finish_run(conn, run, {"parity": 0.5})
    db.create_run(conn, rec, ["new"])
    runs = db.list_runs(conn, rec)
    assert [(r["status"], r["parity"]) for r in runs] == [("done", 0.5), ("running", None)]
