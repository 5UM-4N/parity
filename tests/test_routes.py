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


def test_graphql_grouped_by_operation():
    r = Router(["POST /api/x"], graphql=["/graphql"])
    assert r.match("POST", "/graphql", b'{"operationName":"GetUser","query":"..."}') == (
        "GraphQL GetUser")
    assert r.match("POST", "/graphql", b'{"query":"mutation AddPost($t: String) {x}"}') == (
        "GraphQL AddPost")
    assert r.match("POST", "/graphql", b'{"query":"{ me: viewer { id } }"}') == (
        "GraphQL query viewer")
    assert r.match("POST", "/graphql", b'[{"operationName":"A"},{"operationName":"B"}]') == (
        "GraphQL A+B")
    assert r.match("GET", "/graphql?query=query%20Feed%20%7Bposts%7D") == "GraphQL Feed"
    assert r.match("POST", "/api/x") == "POST /api/x"
