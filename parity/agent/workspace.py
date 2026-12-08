from pathlib import Path

SKIP_DIRS = {"node_modules", ".venv", "__pycache__", ".git", "dist"}
BLOCKED = {".env", "pyproject.toml", "uv.lock"}
MAX_READ = 60_000


class WorkspaceError(Exception):
    pass


class Workspace:
    def __init__(self, old: Path, new: Path):
        self.roots = {"old": old.resolve(), "new": new.resolve()}

    def resolve(self, path: str) -> tuple[str, Path]:
        side, _, rest = path.strip("/").partition("/")
        if side not in self.roots:
            raise WorkspaceError("path must start with old/ or new/")
        root = self.roots[side]
        full = (root / rest).resolve()
        if not full.is_relative_to(root):
            raise WorkspaceError(f"{path} escapes the workspace")
        return side, full

    def list_files(self, path: str = "new") -> list[str]:
        side, full = self.resolve(path)
        if not full.is_dir():
            raise WorkspaceError(f"{path} is not a directory")
        out = []
        for p in sorted(full.rglob("*")):
            if p.is_file() and not SKIP_DIRS & set(p.relative_to(full).parts):
                out.append(f"{side}/{p.relative_to(self.roots[side])}")
        return out

    def read(self, path: str) -> str:
        _, full = self.resolve(path)
        if not full.is_file():
            raise WorkspaceError(f"{path} does not exist")
        text = full.read_text(errors="replace")
        if len(text) > MAX_READ:
            return text[:MAX_READ] + f"\n... truncated ({len(text)} chars)"
        return text

    def write(self, path: str, content: str) -> int:
        side, full = self.resolve(path)
        if side != "new":
            raise WorkspaceError("only files under new/ can be written")
        if full.name in BLOCKED:
            raise WorkspaceError(f"{full.name} is owned by humans")
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content)
        return len(content)
