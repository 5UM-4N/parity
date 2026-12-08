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
