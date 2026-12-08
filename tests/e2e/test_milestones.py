import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import pytest

from parity import cli, config, db

pytestmark = pytest.mark.skipif(not os.environ.get("PARITY_E2E"), reason="set PARITY_E2E=1")

ROOT = Path(__file__).resolve().parents[2]
MUTANT_PORT = 3199
MUTATED = {"GET /api/articles/:slug", "GET /api/tags", "GET /api/user", "POST /api/users/login"}


@pytest.fixture(scope="module")
def recording():
    cfg = config.load(ROOT / "parity.yaml")
    try:
        httpx.get(f"{cfg.old_url}/api/tags", timeout=2)
    except httpx.HTTPError:
        pytest.skip("old service is not running")
    name = f"e2e-{uuid.uuid4().hex[:8]}"
    cli.main(["-c", str(ROOT / "parity.yaml"), "record", "--name", name, "--sessions", "25"])
    cli.main(["-c", str(ROOT / "parity.yaml"), "baseline", "--recording", name])
    return cfg, name


def replay(cfg_path, name, port, monkeypatch):
    monkeypatch.setenv("NEW_PORT", str(port))
    monkeypatch.setenv("NEW_DB_NAME", "realworld_old")
    cfg = config.load(cfg_path)
    cli.main(["-c", str(cfg_path), "replay", "--recording", name])
    with db.connect(cfg.store) as conn:
        run = conn.execute("SELECT max(id) AS id FROM runs").fetchone()["id"]
        return db.get_run(conn, run)["summary"]


def test_milestone_a_old_against_itself(recording, monkeypatch):
    cfg, name = recording
    summary = replay(ROOT / "parity.yaml", name, 3101, monkeypatch)
    assert summary["parity"] == 1.0
    assert summary["totals"].get("mismatch", 0) == 0


def test_milestone_b_mutant_is_caught(recording, monkeypatch):
    cfg, name = recording
    proc = subprocess.Popen([sys.executable, str(ROOT / "tests/e2e/mutant.py"),
                             str(MUTANT_PORT), cfg.old_url])
    try:
        time.sleep(1)
        summary = replay(ROOT / "parity.yaml", name, MUTANT_PORT, monkeypatch)
    finally:
        proc.terminate()
    broken = {ep for ep, c in summary["endpoints"].items() if c.get("mismatch")}
    assert broken == MUTATED & set(summary["endpoints"])
    assert summary["totals"].get("error", 0) == 0
