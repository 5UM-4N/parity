import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import resets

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
    reset_sql: Path | None
    old_src: Path
    new_src: Path
    new_cmd: list[str]
    endpoints: list[str]
    groups: dict[str, list[str]]
    compare: Compare
    accept: list[Accept] = field(default_factory=list)
    # shell commands that reset a side instead of reset_sql, e.g. restart with empty data
    old_reset_cmd: str | None = None
    new_reset_cmd: str | None = None
    # python file with the traffic generator; default is the RealWorld one
    traffic: Path | None = None
    redact: dict | None = None
    # paths that take GraphQL; their requests are grouped by operation name
    graphql: list[str] = field(default_factory=list)
    # outside APIs the service calls: recorded during `record`, mocked during replay
    deps: list[dict] = field(default_factory=list)
    # shell commands that print each side's data after a session, compared like a response
    # reference docs for the agent: a folder, or {cmd: ...} run with the query as $1
    docs: str | dict | None = None
    old_state: str | None = None
    new_state: str | None = None

    def group_of(self, endpoint: str) -> str | None:
        for name, members in self.groups.items():
            if endpoint in members:
                return name
        return None


def _reset_cmd(side: dict) -> str | None:
    if side.get("reset"):
        return resets.command(side["reset"], side["url"])
    return side.get("reset_cmd")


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
        old_db=raw["old"].get("db", ""),
        new_db=raw["new"].get("db", ""),
        reset_sql=root / raw["reset_sql"] if raw.get("reset_sql") else None,
        old_src=root / raw["old"].get("src", "."),
        new_src=root / raw["new"].get("src", "."),
        new_cmd=raw["new"].get("cmd", []),
        endpoints=raw.get("endpoints", []),
        groups=raw.get("groups", {}),
        compare=Compare(**raw.get("compare", {})),
        accept=[Accept(**a) for a in raw.get("accept") or []],
        old_reset_cmd=_reset_cmd(raw["old"]),
        new_reset_cmd=_reset_cmd(raw["new"]),
        traffic=root / raw["traffic"] if raw.get("traffic") else None,
        redact=raw.get("redact"),
        graphql=raw.get("graphql", []),
        deps=raw.get("deps", []),
        docs=raw.get("docs"),
        old_state=raw["old"].get("state"),
        new_state=raw["new"].get("state"),
    )
