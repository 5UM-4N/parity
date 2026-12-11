import json
from dataclasses import dataclass

from .jsonpath import Path, fmt, matches
from .normalize import Normalized

# Difference kinds, from most to least severe.
STATUS = "status"
TYPE = "type"
MISSING = "missing"  # in old, not in new
EXTRA = "extra"  # in new, not in old
VALUE = "value"
SHAPE = "shape"  # a noisy value whose format changed (e.g. date format)
ORDER = "order"
HEADER = "header"
BODY = "body"  # non-JSON body differs

_ABSENT = object()


@dataclass
class Difference:
    kind: str
    path: Path
    old: object = None
    new: object = None

    @property
    def where(self) -> str:
        return fmt(self.path)

    def to_dict(self) -> dict:
        return {"kind": self.kind, "path": self.where, "old": self.old, "new": self.new}


@dataclass
class Rules:
    ignore: tuple[str, ...] = ()
    unordered: tuple[str, ...] = ()

    def ignored(self, path: Path) -> bool:
        return any(matches(p, path) for p in self.ignore)

    def is_unordered(self, path: Path) -> bool:
        return any(matches(p, path) for p in self.unordered)


def compare(old: Normalized, new: Normalized, rules: Rules | None = None) -> list[Difference]:
    rules = rules or Rules()
    diffs: list[Difference] = []
    if old.status != new.status:
        diffs.append(Difference(STATUS, (), old.status, new.status))
    for name in sorted(set(old.headers) | set(new.headers)):
        o, n = old.headers.get(name), new.headers.get(name)
        if o != n:
            diffs.append(Difference(HEADER, (name,), o, n))
    if old.structured and new.structured:
        _cmp(old.body, new.body, (), rules, diffs)
    elif old.body != new.body:
        diffs.append(Difference(BODY, (), _short(old.body), _short(new.body)))
    return diffs


def _cmp(o, n, path: Path, rules: Rules, out: list[Difference]):
    if rules.ignored(path):
        return
    if _kind(o) != _kind(n):
        out.append(Difference(TYPE, path, _short(o), _short(n)))
        return
    if isinstance(o, dict):
        for key in o.keys() | n.keys():
            sub = path + (key,)
            if rules.ignored(sub):
                continue
            ov, nv = o.get(key, _ABSENT), n.get(key, _ABSENT)
            if nv is _ABSENT:
                out.append(Difference(MISSING, sub, _short(ov), None))
            elif ov is _ABSENT:
                out.append(Difference(EXTRA, sub, None, _short(nv)))
            else:
                _cmp(ov, nv, sub, rules, out)
        return
    if isinstance(o, list):
        if rules.is_unordered(path):
            o, n = sorted(o, key=_canon), sorted(n, key=_canon)
        elif o != n and len(o) == len(n) and sorted(map(_canon, o)) == sorted(map(_canon, n)):
            out.append(Difference(ORDER, path, _short(o), _short(n)))
            return
        for i in range(max(len(o), len(n))):
            sub = path + (i,)
            if i >= len(n):
                out.append(Difference(MISSING, sub, _short(o[i]), None))
            elif i >= len(o):
                out.append(Difference(EXTRA, sub, None, _short(n[i])))
            else:
                _cmp(o[i], n[i], sub, rules, out)
        return
    if o != n:
        out.append(Difference(VALUE, path, o, n))


def _kind(v) -> str:
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int | float):
        return "number"
    if v is None:
        return "null"
    return type(v).__name__


def _canon(v) -> str:
    return json.dumps(v, sort_keys=True, default=str)


def _short(v, limit: int = 300):
    if isinstance(v, dict | list):
        text = _canon(v)
        return v if len(text) <= limit else text[:limit] + "…"
    if isinstance(v, str) and len(v) > limit:
        return v[:limit] + "…"
    return v
