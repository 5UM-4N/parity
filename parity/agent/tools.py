import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field

from ..report import table
from .docs import Docs
from .guard import scan
from .workspace import Workspace, WorkspaceError


def _tool(name: str, description: str, props: dict) -> dict:
    return {
        "name": name,
        "description": description,
        "input_schema": {"type": "object", "properties": props,
                         "required": list(props), "additionalProperties": False},
        "strict": True,
        "eager_input_streaming": True,
    }


_STR = {"type": "string"}

SCHEMAS = [
    _tool("list_files", "List files under a directory. Paths start with old/ (the service "
          "being ported, read-only) or new/ (your port).", {"path": _STR}),
    _tool("read_file", "Read a file under old/ or new/.", {"path": _STR}),
    _tool("write_file", "Create or replace a file under new/ with the full content.",
          {"path": _STR, "content": _STR}),
    _tool("run_parity", "Restart the new service, replay the recorded traffic against it and "
          "return parity per endpoint for the group. Slow: call it after a batch of edits.",
          {"group": _STR}),
    _tool("get_mismatches", "Show recorded requests where new differs from old in the last "
          "run, with each difference. Empty endpoint means the whole current group.",
          {"endpoint": _STR, "limit": {"type": "integer"}}),
]

DOCS = _tool("search_docs", "Search the reference docs of the new service's language and "
             "libraries. Use it before guessing syntax or APIs you are unsure of.",
             {"query": _STR})

_TYPES = {"string": str, "integer": int}


def validate(name: str, args) -> str | None:
    schema = next((s for s in [*SCHEMAS, DOCS] if s["name"] == name), None)
    if schema is None:
        return f"unknown tool {name}"
    if not isinstance(args, dict):
        return "input must be an object"
    for key, spec in schema["input_schema"]["properties"].items():
        if not isinstance(args.get(key), _TYPES[spec["type"]]):
            return f"{key} must be a {spec['type']}"
    return None


@dataclass
class Toolbox:
    ws: Workspace
    prints: set[str]
    groups: dict[str, list[str]]
    run_parity: Callable[[], dict]
    mismatches: Callable[[int, list[str], int], str]
    docs: Docs | None = None
    last_run: int | None = None
    group: str | None = None
    history: list[dict] = field(default_factory=list)

    @property
    def schemas(self) -> list[dict]:
        return [*SCHEMAS, DOCS] if self.docs else SCHEMAS

    def call(self, name: str, args) -> tuple[str, bool]:
        if err := validate(name, args):
            return err, True
        if name == "search_docs" and not self.docs:
            return "no docs configured", True
        try:
            return getattr(self, f"_{name}")(**args), False
        except (WorkspaceError, RuntimeError, TimeoutError, subprocess.TimeoutExpired) as e:
            return str(e), True

    def _search_docs(self, query):
        return self.docs.search(query)

    def _list_files(self, path):
        return "\n".join(self.ws.list_files(path)) or "(empty)"

    def _read_file(self, path):
        return self.ws.read(path)

    def _write_file(self, path, content):
        if hits := scan(content, self.prints):
            raise WorkspaceError(
                "rejected: the file hard-codes values from the recorded traffic "
                f"({', '.join(hits[:3])}). Implement the behaviour instead.")
        return f"wrote {self.ws.write(path, content)} chars to {path}"

    def _run_parity(self, group):
        if group not in self.groups:
            raise WorkspaceError(f"unknown group {group}; one of {', '.join(self.groups)}")
        self.group = group
        summary = self.run_parity()
        self.last_run = summary["run"]
        eps = {k: v for k, v in summary["endpoints"].items() if k in self.groups[group]}
        g = summary["groups"].get(group, {})
        self.history.append({"run": self.last_run, "group": group, "parity": g.get("parity")})
        return f"run {self.last_run}\n" + table({"endpoints": eps, "totals": g,
                                                 "parity": g.get("parity")})

    def _get_mismatches(self, endpoint, limit):
        if self.last_run is None:
            raise WorkspaceError("call run_parity first")
        known = self.groups.get(self.group, [])
        if endpoint and endpoint not in known:
            raise WorkspaceError(f"unknown endpoint {endpoint!r}; one of {', '.join(known)}")
        eps = [endpoint] if endpoint else known
        return self.mismatches(self.last_run, eps, max(1, min(limit, 20)))
