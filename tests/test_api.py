import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from parity import db  # noqa: E402
from parity.api.app import create_app  # noqa: E402


@pytest.fixture
def client(conn, pg_url):
    return TestClient(create_app(pg_url))


def seed(conn):
    rec = db.create_recording(conn, "r1", "realworld")
    rid = conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, status) "
        "VALUES (%s, 's1', 0, 'GET', '/api/tags', 200) RETURNING id", (rec,)
    ).fetchone()["id"]
    run = db.create_run(conn, rec, ["new"], label="try")
    db.save_results(conn, run, [(rid, "GET /api/tags", "tags", "mismatch", [{"kind": "order"}])])
    db.finish_run(conn, run, {"parity": 0.0})
    return run


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_recordings_and_runs(client, conn):
    run = seed(conn)
    assert client.get("/api/recordings").json()[0]["name"] == "r1"
    runs = client.get("/api/recordings/r1/runs").json()
    assert [(r["id"], r["label"], r["parity"]) for r in runs] == [(run, "try", 0.0)]
    assert client.get("/api/recordings/nope/runs").status_code == 404


def test_run_and_mismatches(client, conn):
    run = seed(conn)
    assert client.get(f"/api/runs/{run}").json()["summary"] == {"parity": 0.0}
    assert client.get("/api/runs/9999").status_code == 404
    rows = client.get(f"/api/runs/{run}/mismatches", params={"group": "tags"}).json()
    assert rows[0]["url"] == "/api/tags"
    assert client.get(f"/api/runs/{run}/mismatches", params={"group": "users"}).json() == []
