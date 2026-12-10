import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

_ENV = re.compile(r"\$\{(\w+)(?::-([^}]*))?\}")


def _expand(value):
    if isinstance(value, str):
        return _ENV.sub(lambda m: os.environ.get(m.group(1), m.group(2) or ""), value)
    if isinstance(value, list):
        return [_expand(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    return value


@dataclass
class Compare:
    headers: list[str] = field(default_factory=lambda: ["content-type"])
    ignore: list[str] = field(default_factory=list)
    unordered: list[str] = field(default_factory=list)


@dataclass
class Accept:
    endpoint: str
    kind: str
    reason: str
    path: str | None = None
    # limit the rule to these recorded request ids
    requests: list[int] | None = None


@dataclass
class Config:
    root: Path
    target: str
    store: str
    old_url: str
    new_url: str
    old_db: str
    new_db: str
    reset_sql: Path
    old_src: Path
    new_src: Path
    new_cmd: list[str]
    endpoints: list[str]
    groups: dict[str, list[str]]
    compare: Compare
    accept: list[Accept] = field(default_factory=list)

    def group_of(self, endpoint: str) -> str | None:
        for name, members in self.groups.items():
            if endpoint in members:
                return name
        return None


def load(path: str | Path = "parity.yaml") -> Config:
    path = Path(path).resolve()
    raw = _expand(yaml.safe_load(path.read_text()))
    root = path.parent
    return Config(
        root=root,
        target=raw["target"],
        store=raw["store"],
        old_url=raw["old"]["url"],
        new_url=raw["new"]["url"],
        old_db=raw["old"]["db"],
        new_db=raw["new"]["db"],
        reset_sql=root / raw["reset_sql"],
        old_src=root / raw["old"]["src"],
        new_src=root / raw["new"]["src"],
        new_cmd=raw["new"].get("cmd", []),
        endpoints=raw.get("endpoints", []),
        groups=raw.get("groups", {}),
        compare=Compare(**raw.get("compare", {})),
        accept=[Accept(**a) for a in raw.get("accept") or []],
    )
