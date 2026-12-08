"""Minimal JSON paths: $.a.b[0]. Patterns support [*] (any index), .* (any key), .. (any depth)."""

import re
from functools import lru_cache

Path = tuple[str | int, ...]
ANY = "*"
DEEP = "**"

_TOKEN = re.compile(r"\.\.|\.([^.\[]+)|\[(\*|\d+)\]")


def fmt(path: Path) -> str:
    out = "$"
    for t in path:
        out += f"[{t}]" if isinstance(t, int) else f".{t}"
    return out


def generalize(path: Path) -> str:
    """$.articles[3].slug -> $.articles[*].slug, so one rule covers every index."""
    return fmt(tuple(ANY if isinstance(t, int) else t for t in path)).replace(".*", "[*]")


@lru_cache(maxsize=1024)
def compile_pattern(pattern: str) -> tuple:
    if not pattern.startswith("$"):
        raise ValueError(f"path must start with $: {pattern}")
    rest, tokens, pos = pattern[1:], [], 0
    while pos < len(rest):
        m = _TOKEN.match(rest, pos)
        if not m:
            raise ValueError(f"bad path: {pattern}")
        if m.group(0) == "..":
            tokens.append(DEEP)
        elif m.group(1) is not None:
            tokens.append(m.group(1))
        elif m.group(2) == "*":
            tokens.append(ANY)
        else:
            tokens.append(int(m.group(2)))
        pos = m.end()
        # "$..name": the key after ".." has no leading dot.
        if tokens[-1] == DEEP and pos < len(rest) and rest[pos] not in ".[":
            end = pos
            while end < len(rest) and rest[end] not in ".[":
                end += 1
            tokens.append(rest[pos:end])
            pos = end
    return tuple(tokens)


def matches(pattern: str, path: Path) -> bool:
    return _match(compile_pattern(pattern), tuple(path))


def _match(pat: tuple, path: Path) -> bool:
    if not pat:
        return not path
    head = pat[0]
    if head == DEEP:
        return any(_match(pat[1:], path[i:]) for i in range(len(path) + 1))
    if not path:
        return False
    if head == ANY or head == path[0]:
        return _match(pat[1:], path[1:])
    return False
