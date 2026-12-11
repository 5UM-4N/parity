import os
import signal
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from .config import Config

BINARIES = ("recorder", "replayer", "deps")
REPO = Path(__file__).resolve().parents[1]


def wait_port(host: str, port: int, timeout: float = 15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.2)
    raise TimeoutError(f"{host}:{port} did not open")


MODULE = "github.com/ThiruvarankanM/parity/engine"


def bin_dir(cfg: Config) -> Path:
    if os.environ.get("PARITY_BIN_DIR"):
        return Path(os.environ["PARITY_BIN_DIR"])
    if (REPO / "engine").is_dir():
        return REPO / ".parity" / "bin"
    return Path.home() / ".cache" / "parity" / "bin"


def build(cfg: Config) -> Path:
    out = bin_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    for name in BINARIES:
        if (REPO / "engine").is_dir():
            subprocess.run(["go", "build", "-o", str(out / name), f"./cmd/{name}"],
                           cwd=REPO / "engine", check=True)
        else:
            # installed from a wheel: fetch the engine with go install
            subprocess.run(["go", "install", f"{MODULE}/cmd/{name}@latest"], check=True,
                           env={**os.environ, "GOBIN": str(out)})
    return out


def binary(cfg: Config, name: str) -> str:
    path = bin_dir(cfg) / name
    if os.environ.get("PARITY_BIN_DIR") and path.exists():
        return str(path)
    if not path.exists() or os.environ.get("PARITY_REBUILD") or _stale(path):
        build(cfg)
    return str(path)


def _stale(path: Path) -> bool:
    if not (REPO / "engine").is_dir():
        return False
    built = path.stat().st_mtime
    return any(f.stat().st_mtime > built for f in (REPO / "engine").rglob("*.go"))


def replay(cfg: Config, run_id: int):
    args = [binary(cfg, "replayer"), "-store", cfg.store, "-run", str(run_id),
            "-side", f"old={cfg.old_url},{_reset(cfg.old_db, cfg.old_reset_cmd)}",
            "-side", f"new={cfg.new_url},{_reset(cfg.new_db, cfg.new_reset_cmd)}"]
    if cfg.reset_sql:
        args += ["-reset", str(cfg.reset_sql)]
    for side, cmd in (("old", cfg.old_state), ("new", cfg.new_state)):
        if cmd:
            args += ["-state", f"{side}={cmd}"]
    with deps(cfg, "mock", ["-run", str(run_id)]):
        subprocess.run(args, check=True, cwd=cfg.root)


def _reset(db: str, cmd: str | None) -> str:
    return f"cmd:{cmd}" if cmd else db


def start_recorder(cfg: Config, name: str, listen: str, extra: list[str] = ()) -> subprocess.Popen:
    return subprocess.Popen(
        [
            binary(cfg, "recorder"),
            "-listen", listen,
            "-target", cfg.old_url,
            "-store", cfg.store,
            "-recording", name,
            "-target-name", cfg.target,
            *extra,
        ]
    )


@contextmanager
def deps(cfg: Config, mode: str, source: list[str]):
    if not cfg.deps:
        yield
        return
    args = [binary(cfg, "deps"), "-mode", mode, "-store", cfg.store, "-target-name", cfg.target,
            *source]
    for d in cfg.deps:
        args += ["-dep", f"{d['name']}={d['listen']},{d.get('url', '')}"]
    proc = subprocess.Popen(args)
    try:
        for d in cfg.deps:
            host, port = d["listen"].rsplit(":", 1)
            wait_port(host or "127.0.0.1", int(port))
        yield
    finally:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=30)
