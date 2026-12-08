import json

from parity.findings import render, scan
from parity.routes import Router

ROUTER = Router(["POST /api/articles/:slug/favorite", "POST /api/profiles/:username/follow",
                 "GET /api/tags"])


def row(method, url, status, body):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return {"method": method, "url": url, "status": status, "resp_body": raw}


ROWS = [
    row("POST", "/api/articles/a-1/favorite", 200,
        {"article": {"favoritedBy": [{"id": 1, "password": "$2b$10$abc"}]}}),
    row("POST", "/api/articles/b-2/favorite", 200,
        {"article": {"favoritedBy": [{"id": 2, "password": "$2b$10$def"}]}}),
    row("POST", "/api/profiles/ghost/follow", 500,
        b"Error: not found\n    at follow (/app/src/profile.service.ts:42:11)"),
    row("GET", "/api/tags", 200, {"tags": ["a"], "password": ""}),
]


def test_scan():
    found = scan(ROWS, ROUTER)
    assert found["leaks"] == [{"endpoint": "POST /api/articles/:slug/favorite",
                               "path": "$.article.favoritedBy[*].password", "count": 2}]
    assert found["errors"][0]["endpoint"] == "POST /api/profiles/:username/follow"
    assert found["errors"][0]["count"] == 1
    assert "profile.service.ts:42" in found["traces"][0]["sample"]


def test_render():
    baseline = {"totals": {"match": 9, "flaky": 1},
                "noise": {"fields": {"GET /api/articles": {"$.articles[*].updatedAt": "shape"}}}}
    candidate = {"parity": 0.5, "endpoints": {"GET /api/tags": {"parity": 0.5},
                                              "GET /api/user": {"parity": 1.0}}}
    md = render("rw1", scan(ROWS, ROUTER), baseline, candidate)
    assert md.startswith("# Findings: rw1")
    assert "`$.article.favoritedBy[*].password` (2 responses)" in md
    assert "1 of 10 requests were flaky" in md
    assert "`$.articles[*].updatedAt`: shape" in md
    assert "`GET /api/tags`: 50.0%" in md and "GET /api/user" not in md


def test_render_empty():
    md = render("x", {"leaks": [], "errors": [], "traces": []}, None, None)
    assert md.count("None found.") == 3
