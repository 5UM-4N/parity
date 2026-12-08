from parity.routes import Router

R = Router(
    [
        "GET /api/articles/:slug",
        "GET /api/articles/feed",
        "DELETE /api/articles/:slug/comments/:id",
        "GET /api/articles",
    ]
)


def test_literal_beats_param():
    assert R.match("GET", "/api/articles/feed?limit=5") == "GET /api/articles/feed"
    assert R.match("get", "/api/articles/hello-1") == "GET /api/articles/:slug"


def test_query_and_trailing_slash_ignored():
    assert R.match("GET", "/api/articles/?tag=x") == "GET /api/articles"


def test_method_must_match():
    got = R.match("DELETE", "/api/articles/a/comments/3")
    assert got == "DELETE /api/articles/:slug/comments/:id"
    assert R.match("POST", "/api/articles/a/comments/3") == "POST /api/articles/a/comments/:n"


def test_unknown_path_falls_back_with_numbers_hidden():
    assert R.match("GET", "/health/42") == "GET /health/:n"
