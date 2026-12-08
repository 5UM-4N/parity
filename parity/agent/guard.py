import re
from collections.abc import Iterable

from ..normalize import parse_body

_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")
MIN_LEN = 8


def _leaves(value) -> Iterable[str]:
    if isinstance(value, dict):
        for v in value.values():
            yield from _leaves(v)
    elif isinstance(value, list):
        for v in value:
            yield from _leaves(v)
    elif isinstance(value, str):
        yield value


def fingerprints(request_bodies: Iterable[bytes | None]) -> set[str]:
    # Values the simulator typed in: a real port can never know them.
    out = set()
    for raw in request_bodies:
        body, is_json = parse_body(bytes(raw or b""))
        if not is_json:
            continue
        for s in _leaves(body):
            s = s.strip()
            if len(s) >= MIN_LEN and any(c.isalpha() for c in s):
                out.add(s)
    return out


def scan(text: str, prints: set[str]) -> list[str]:
    hits = sorted(p for p in prints if p in text)
    hits += _JWT.findall(text)
    return hits
