import os
import subprocess
from pathlib import Path

from .config import Config

BINARIES = ("recorder", "replayer")
REPO = Path(__file__).resolve().parents[1]


def bin_dir(cfg: Config) -> Path:
    return REPO / ".parity" / "bin"


def build(cfg: Config) -> Path:
    out = bin_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    for name in BINARIES:
        subprocess.run(
            ["go", "build", "-o", str(out / name), f"./cmd/{name}"],
            cwd=REPO / "engine", check=True,
        )
    return out


def binary(cfg: Config, name: str) -> str:
    path = bin_dir(cfg) / name
    if not path.exists() or os.environ.get("PARITY_REBUILD") or _stale(path):
        build(cfg)
    return str(path)


def _stale(path: Path) -> bool:
    built = path.stat().st_mtime
    return any(f.stat().st_mtime > built for f in (REPO / "engine").rglob("*.go"))


def replay(cfg: Config, run_id: int):
    args = [binary(cfg, "replayer"), "-store", cfg.store, "-run", str(run_id),
            "-side", f"old={cfg.old_url},{_reset(cfg.old_db, cfg.old_reset_cmd)}",
            "-side", f"new={cfg.new_url},{_reset(cfg.new_db, cfg.new_reset_cmd)}"]
    if cfg.reset_sql:
        args += ["-reset", str(cfg.reset_sql)]
    subprocess.run(args, check=True, cwd=cfg.root)


def _reset(db: str, cmd: str | None) -> str:
    return f"cmd:{cmd}" if cmd else db


def start_recorder(cfg: Config, name: str, listen: str) -> subprocess.Popen:
    return subprocess.Popen(
        [
            binary(cfg, "recorder"),
            "-listen", listen,
            "-target", cfg.old_url,
            "-store", cfg.store,
            "-recording", name,
            "-target-name", cfg.target,
        ]
    )
