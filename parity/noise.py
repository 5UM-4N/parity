import re
from collections import defaultdict
from dataclasses import dataclass, field

from . import differ
from .differ import Difference
from .jsonpath import generalize

SHAPE, TYPE, PRESENCE, ORDER = "shape", "type", "presence", "order"
_RANK = {SHAPE: 0, TYPE: 1, ORDER: 1, PRESENCE: 2}
_DIGITS = re.compile(r"\d")


def shape(value) -> str:
    if isinstance(value, str):
        return "str:" + _DIGITS.sub("9", value)
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int | float):
        return "number"
    return type(value).__name__


@dataclass
class NoiseModel:
    # endpoint -> generalized path -> mode
    fields: dict[str, dict[str, str]] = field(default_factory=lambda: defaultdict(dict))
    flaky_status: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def learn(self, endpoint: str, diffs: list[Difference]) -> bool:
        # feed old-vs-old diffs; False means the status itself was unstable
        stable = True
        for d in diffs:
            if d.kind == differ.STATUS:
                self.flaky_status[endpoint] += 1
                stable = False
                continue
            mode = _mode_for(d)
            if mode:
                self._set(endpoint, _key(d), mode)
        return stable

    def _set(self, endpoint: str, key: str, mode: str):
        current = self.fields[endpoint].get(key)
        if current is None or _RANK[mode] > _RANK[current]:
            self.fields[endpoint][key] = mode

    def filter(self, endpoint: str, diffs: list[Difference]) -> list[Difference]:
        noisy = self.fields.get(endpoint, {})
        kept = []
        for d in diffs:
            mode = noisy.get(_key(d))
            if mode is None:
                kept.append(d)
            elif mode == PRESENCE and d.kind in (differ.MISSING, differ.EXTRA, differ.VALUE):
                continue
            elif mode == ORDER and d.kind == differ.ORDER:
                continue
            elif d.kind == differ.VALUE and mode == SHAPE:
                if shape(d.old) != shape(d.new):
                    kept.append(Difference(differ.SHAPE, d.path, d.old, d.new))
            elif d.kind == differ.VALUE and mode == TYPE:
                continue
            else:
                kept.append(d)
        return kept

    def to_dict(self) -> dict:
        return {"fields": {k: dict(v) for k, v in self.fields.items()},
                "flaky_status": dict(self.flaky_status)}

    @classmethod
    def from_dict(cls, data: dict) -> "NoiseModel":
        m = cls()
        for ep, paths in data.get("fields", {}).items():
            m.fields[ep].update(paths)
        m.flaky_status.update(data.get("flaky_status", {}))
        return m


def _key(d: Difference) -> str:
    if d.kind == differ.HEADER:
        return f"header:{d.path[0]}"
    return generalize(d.path)


def _mode_for(d: Difference) -> str | None:
    if d.kind in (differ.MISSING, differ.EXTRA, differ.TYPE, differ.BODY):
        return PRESENCE if d.kind != differ.BODY else TYPE
    if d.kind == differ.ORDER:
        return ORDER
    if d.kind in (differ.VALUE, differ.HEADER):
        return SHAPE if shape(d.old) == shape(d.new) else TYPE
    return None
