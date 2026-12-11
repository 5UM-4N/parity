import json
import re
import shutil
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from parity import config
from parity.api.app import create_app

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dashboard" / "snapshot"
LIMIT = 5


def key(path: str) -> str:
    # same rule as fileFor() in dashboard/lib/api.ts
    return re.sub(r"[^a-zA-Z0-9]+", "_", path).strip("_") + ".json"


def main(names: list[str]):
    cfg = config.load(ROOT / "parity.yaml")
    client = TestClient(create_app(cfg.store, endpoints={cfg.target: cfg.endpoints}))

    def save(path: str):
        r = client.get(path)
        r.raise_for_status()
        (OUT / key(path)).write_text(json.dumps(r.json(), separators=(",", ":"), default=str))
        return r.json()

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    recs = [r for r in client.get("/api/recordings").json() if r["name"] in names]
    (OUT / key("/api/recordings")).write_text(json.dumps(recs, default=str))
    for rec in recs:
        save(f"/api/recordings/{rec['name']}/findings")
        for run in save(f"/api/recordings/{rec['name']}/runs"):
            r = save(f"/api/runs/{run['id']}")
            eps = (r.get("summary") or {}).get("endpoints", {})
            for ep, c in eps.items():
                if c.get("mismatch"):
                    save(f"/api/runs/{run['id']}/mismatches?endpoint={ep}&limit={LIMIT}")
    files = list(OUT.iterdir())
    print(f"{len(files)} files, {sum(f.stat().st_size for f in files) // 1024} KB in {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["rw1", "ci-check2"])
