import json

import pytest

from parity import analyze, config, db

YAML = """
target: demo
store: x
reset_sql: reset.sql
old: {url: "http://o", db: "x", src: old}
new: {url: "http://n", db: "x", src: new}
endpoints: [GET /api/articles/:slug, GET /api/tags]
groups: {articles: [GET /api/articles/:slug], tags: [GET /api/tags]}
"""


@pytest.fixture
def cfg(tmp_path):
    (tmp_path / "parity.yaml").write_text(YAML)
    return config.load(tmp_path / "parity.yaml")


def add_request(conn, rec, seq, url):
    return conn.execute(
        "INSERT INTO requests (recording_id, session, seq, method, url, status) "
        "VALUES (%s, 's', %s, 'GET', %s, 200) RETURNING id", (rec, seq, url)
    ).fetchone()["id"]


def add_replay(conn, run, rid, side, body, status=200, error=""):
    conn.execute(
        "INSERT INTO replays (run_id, request_id, side, status, headers, body, error) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (run, rid, side, status, json.dumps({"content-type": "application/json"}),
         json.dumps(body).encode(), error),
    )


def test_analyze_end_to_end(conn, cfg):
    rec = db.create_recording(conn, "r", "demo")
    article = add_request(conn, rec, 0, "/api/articles/hello-1")
    tags = add_request(conn, rec, 1, "/api/tags")
    shaky = add_request(conn, rec, 2, "/api/tags?x=1")

    base = db.create_run(conn, rec, ["old", "old2"])
    t1, t2 = "2024-01-01T10:00:00.111Z", "2024-01-01T10:00:00.222Z"
    add_replay(conn, base, article, "old", {"a": {"title": "Hi", "updatedAt": t1}})
    add_replay(conn, base, article, "old2", {"a": {"title": "Hi", "updatedAt": t2}})
    add_replay(conn, base, tags, "old", {"tags": ["x", "y"]})
    add_replay(conn, base, tags, "old2", {"tags": ["x", "y"]})
    add_replay(conn, base, shaky, "old", {}, status=200)
    add_replay(conn, base, shaky, "old2", {}, status=500)
    analyze.analyze(conn, cfg, base)

    cand = db.create_run(conn, rec, ["new"], baseline=base)
    add_replay(conn, cand, article, "new", {"a": {"title": "Hi", "updatedAt": "2025-06-01 10:00"}})
    add_replay(conn, cand, tags, "new", {"tags": ["x", "y"]})
    add_replay(conn, cand, shaky, "new", {})
    summary = analyze.analyze(conn, cfg, cand)

    assert summary["totals"] == {"mismatch": 1, "match": 1, "flaky": 1}
    assert summary["parity"] == 0.5
    assert summary["groups"]["tags"]["parity"] == 1.0
    assert summary["groups"]["articles"]["parity"] == 0.0

    diffs = conn.execute(
        "SELECT diffs FROM results WHERE run_id = %s AND request_id = %s", (cand, article)
    ).fetchone()["diffs"]
    assert [d["kind"] for d in diffs] == ["shape"]
    assert db.get_run(conn, cand)["status"] == "done"


def test_analyze_needs_baseline(conn, cfg):
    rec = db.create_recording(conn, "r", "demo")
    run = db.create_run(conn, rec, ["new"])
    with pytest.raises(ValueError):
        analyze.analyze(conn, cfg, run)


def test_judge_new_side_error():
    from parity.differ import Rules
    from parity.noise import NoiseModel

    old = {"status": 200, "headers": {}, "body": b"{}", "error": ""}
    new = {"status": 0, "headers": {}, "body": b"", "error": "connection refused"}
    verdict, diffs = analyze.judge(old, new, "GET /x", NoiseModel(), Rules(), [])
    assert verdict == "mismatch" and diffs[0].kind == "error"
    assert analyze.judge(None, new, "GET /x", NoiseModel(), Rules(), [])[0] == "error"


def test_accepted_divergence():
    from parity.config import Accept
    from parity.differ import Rules
    from parity.noise import NoiseModel

    def row(status, body):
        return {"status": status, "headers": {}, "body": json.dumps(body).encode(), "error": ""}

    ep = "POST /api/profiles/:username/follow"
    accept = [Accept(ep, "type", "old service leaks a stack trace", path="$")]
    old, new = row(500, "Error at /app/src/x.ts:12"), row(500, {"message": "user not found"})
    verdict, diffs = analyze.judge(old, new, ep, NoiseModel(), Rules(), [], accept)
    assert verdict == analyze.ACCEPTED and diffs
    verdict, _ = analyze.judge(old, new, ep, NoiseModel(), Rules(), [], [])
    assert verdict == analyze.MISMATCH
    verdict, _ = analyze.judge(old, new, "GET /api/tags", NoiseModel(), Rules(), [], accept)
    assert verdict == analyze.MISMATCH
    only = [Accept(ep, "type", "one reviewed request", path="$", requests=[7])]
    assert analyze.judge(old, new, ep, NoiseModel(), Rules(), [], only, 7)[0] == analyze.ACCEPTED
    assert analyze.judge(old, new, ep, NoiseModel(), Rules(), [], only, 8)[0] == analyze.MISMATCH


def test_accepted_counts_as_parity():
    rows = [(1, "e", "g", "match", []), (2, "e", "g", "accepted", []),
            (3, "e", "g", "mismatch", [])]
    assert analyze.summarize(rows)["parity"] == 0.6667
