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
    db.create_recording(conn, "g1", "gotify")
    recs = client.get("/api/recordings").json()
    assert [(r["target"], r["name"], r["latest_run"], r["parity"]) for r in recs] == [
        ("gotify", "g1", None, None), ("realworld", "r1", run, 0.0)]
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


def test_replay_enqueues(conn, pg_url):
    seed(conn)
    queued = []
    client = TestClient(create_app(pg_url, lambda *a: queued.append(a)))
    assert client.post("/api/recordings/r1/replays", json={}).status_code == 409
    rec = db.recording_id(conn, "r1")
    db.finish_run(conn, db.create_run(conn, rec, ["old", "old2"]), {"parity": 1.0})
    res = client.post("/api/recordings/r1/replays", json={"label": "x", "start": False})
    assert res.status_code == 202
    assert queued == [(res.json()["run"], False, "realworld")]
    assert db.get_run(conn, res.json()["run"])["label"] == "x"


def test_findings(conn, pg_url):
    rec = db.create_recording(conn, "r1", "realworld")
    conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, status, resp_body) "
        "VALUES (%s, 's1', 0, 'POST', '/api/articles/a/favorite', 200, %s)",
        (rec, b'{"article": {"author": {"password": "$2a$10$x"}}}'),
    )
    eps = {"realworld": ["POST /api/articles/:slug/favorite"]}
    client = TestClient(create_app(pg_url, endpoints=eps))
    found = client.get("/api/recordings/r1/findings").json()
    assert found["leaks"] == [{"endpoint": "POST /api/articles/:slug/favorite",
                               "path": "$.article.author.password", "count": 1}]
    assert client.get("/api/recordings/nope/findings").status_code == 404


def test_replay_without_queue(client, conn):
    seed(conn)
    assert client.post("/api/recordings/r1/replays", json={}).status_code == 503
