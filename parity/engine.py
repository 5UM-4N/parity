import os
import subprocess
from pathlib import Path

from .config import Config

BINARIES = ("recorder", "replayer")


def bin_dir(cfg: Config) -> Path:
    return cfg.root / ".parity" / "bin"


def build(cfg: Config) -> Path:
    out = bin_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    for name in BINARIES:
        subprocess.run(
            ["go", "build", "-o", str(out / name), f"./cmd/{name}"],
            cwd=cfg.root / "engine", check=True,
        )
    return out


def binary(cfg: Config, name: str) -> str:
    path = bin_dir(cfg) / name
    if not path.exists() or os.environ.get("PARITY_REBUILD"):
        build(cfg)
    return str(path)


def replay(cfg: Config, run_id: int):
    subprocess.run(
        [
            binary(cfg, "replayer"),
            "-store", cfg.store,
            "-run", str(run_id),
            "-reset", str(cfg.reset_sql),
            "-side", f"old={cfg.old_url},{cfg.old_db}",
            "-side", f"new={cfg.new_url},{cfg.new_db}",
        ],
        check=True,
    )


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
