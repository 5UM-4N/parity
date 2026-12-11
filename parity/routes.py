import json
import re
from urllib.parse import parse_qs, urlsplit

GQL_OP = re.compile(r"^\s*(query|mutation|subscription)\b\s*([_A-Za-z]\w*)?")
GQL_FIELD = re.compile(r"\{\s*(?:[_A-Za-z]\w*\s*:\s*)?([_A-Za-z]\w*)")


class Router:
    """Maps a concrete request to its endpoint template, e.g. GET /api/articles/x -> :slug."""

    def __init__(self, endpoints: list[str], graphql: list[str] = ()):
        self._graphql = set(graphql)
        self._routes = []
        for ep in endpoints:
            method, path = ep.split(" ", 1)
            segs = _segments(path)
            literals = sum(1 for s in segs if not s.startswith(":"))
            self._routes.append((method.upper(), segs, literals, ep))
        # More literal segments win: /articles/feed beats /articles/:slug.
        self._routes.sort(key=lambda r: -r[2])

    def match(self, method: str, url: str, body: bytes = b"") -> str:
        method = method.upper()
        parts = urlsplit(url)
        if parts.path in self._graphql:
            return graphql_endpoint(body, parts.query)
        segs = _segments(parts.path)
        for m, tmpl, _, ep in self._routes:
            if m == method and _fits(tmpl, segs):
                return ep
        return f"{method} /" + "/".join(":n" if s.isdigit() else s for s in segs)


def _segments(path: str) -> list[str]:
    return [s for s in path.split("/") if s]


def _fits(tmpl: list[str], segs: list[str]) -> bool:
    if len(tmpl) != len(segs):
        return False
    return all(t.startswith(":") or t == s for t, s in zip(tmpl, segs, strict=True))


# GraphQL sends everything to one URL; name the endpoint after the operation instead
def graphql_endpoint(body: bytes, query: str = "") -> str:
    try:
        payload = json.loads(body) if body else None
    except ValueError:
        payload = None
    if payload is None:
        q = parse_qs(query)
        payload = {"operationName": q.get("operationName", [None])[0],
                   "query": q.get("query", [""])[0]}
    ops = payload if isinstance(payload, list) else [payload]
    return "GraphQL " + "+".join(_op_name(op) for op in ops if isinstance(op, dict))


def _op_name(op: dict) -> str:
    if op.get("operationName"):
        return op["operationName"]
    q = op.get("query") or ""
    m = GQL_OP.match(q)
    if m and m[2]:
        return m[2]
    f = GQL_FIELD.search(q)
    return f"{m[1] if m else 'query'} {f[1]}" if f else "anonymous"
