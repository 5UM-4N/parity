import re
import subprocess
from pathlib import Path

MAX_OUT = 8000
SECTION = 40
HEADING = re.compile(r"^(#{1,4} |=+$|-+$)")


class Docs:
    """Answers search_docs from a folder of docs, or by running a command with the query."""

    def __init__(self, spec, root: Path):
        self.cmd = spec.get("cmd") if isinstance(spec, dict) else None
        self.dir = None if self.cmd else root / spec
        self.root = root
        self._sections: list[tuple[str, int, str]] | None = None

    def search(self, query: str) -> str:
        if self.cmd:
            out = subprocess.run(["sh", "-c", self.cmd + ' "$1"', "docs", query], cwd=self.root,
                                 capture_output=True, text=True, timeout=60)
            return (out.stdout or out.stderr)[:MAX_OUT] or "no results"
        terms = [t for t in re.findall(r"\w+", query.lower()) if len(t) > 1]
        scored = []
        for path, line, text in self.sections():
            low = text.lower()
            hits = [low.count(t) for t in terms]
            if any(hits):
                scored.append((sum(1 for h in hits if h) * 100 + sum(hits), path, line, text))
        scored.sort(key=lambda s: -s[0])
        out = "\n\n".join(f"--- {p}:{n}\n{t[:1500]}" for _, p, n, t in scored[:5])
        return out[:MAX_OUT] or f"nothing in the docs matches {query!r}"

    def sections(self) -> list[tuple[str, int, str]]:
        if self._sections is None:
            self._sections = []
            for f in sorted(self.dir.rglob("*")):
                if f.is_file() and not any(p.startswith(".") for p in f.parts):
                    self._sections += _split(f.relative_to(self.dir).as_posix(), f)
        return self._sections


def _split(name: str, f: Path) -> list[tuple[str, int, str]]:
    try:
        lines = f.read_text().splitlines()
    except (UnicodeDecodeError, OSError):
        return []
    out, start = [], 0
    for i, line in enumerate(lines + ["# end"]):
        if i > start and (HEADING.match(line) or i - start >= SECTION):
            out.append((name, start + 1, "\n".join(lines[start:i]).strip()))
            start = i
    return [s for s in out if s[2]]
