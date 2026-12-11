import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .config import Config


class Service:
    def __init__(self, cfg: Config, log_path: Path | None = None):
        self.cfg = cfg
        self.proc: subprocess.Popen | None = None
        self.log_path = log_path or cfg.root / ".parity" / "new-service.log"

    def env(self) -> dict:
        return {**os.environ, "DATABASE_URL": self.cfg.new_db,
                "JWT_SECRET": os.environ.get("JWT_SECRET", "parity-secret")}

    def start(self, timeout: float = 20):
        if not self.cfg.new_cmd:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        log = open(self.log_path, "w")
        self.proc = subprocess.Popen(self.cfg.new_cmd, cwd=self.cfg.root, env=self.env(),
                                     stdout=log, stderr=subprocess.STDOUT)
        self._wait(timeout)

    def _wait(self, timeout: float):
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError(f"new service exited:\n{self.log_tail()}")
            try:
                httpx.get(self.cfg.new_url, timeout=0.5)
                return
            except httpx.HTTPError:
                time.sleep(0.2)
        self.stop()
        raise TimeoutError(f"new service did not answer on {self.cfg.new_url}")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def restart(self):
        self.stop()
        self.start()

    def log_tail(self, lines: int = 40) -> str:
        if not self.log_path.exists():
            return ""
        return "\n".join(self.log_path.read_text(errors="replace").splitlines()[-lines:])

    @property
    def port(self) -> int:
        return urlparse(self.cfg.new_url).port or 80

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()
