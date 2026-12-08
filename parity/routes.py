from urllib.parse import urlsplit


class Router:
    """Maps a concrete request to its endpoint template, e.g. GET /api/articles/x -> :slug."""

    def __init__(self, endpoints: list[str]):
        self._routes = []
        for ep in endpoints:
            method, path = ep.split(" ", 1)
            segs = _segments(path)
            literals = sum(1 for s in segs if not s.startswith(":"))
            self._routes.append((method.upper(), segs, literals, ep))
        # More literal segments win: /articles/feed beats /articles/:slug.
        self._routes.sort(key=lambda r: -r[2])

    def match(self, method: str, url: str) -> str:
        method = method.upper()
        segs = _segments(urlsplit(url).path)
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
