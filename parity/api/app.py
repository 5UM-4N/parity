import os
from collections.abc import Iterator

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel

from .. import config, db, findings
from . import jobs


class ReplayIn(BaseModel):
    label: str = "api"
    start: bool = True


def create_app(store: str, enqueue=None, endpoints: dict[str, list[str]] | None = None) -> FastAPI:
    app = FastAPI(title="parity")

    def conn() -> Iterator:
        with db.connect(store) as c:
            yield c

    def recording(name: str, c=Depends(conn)) -> int:
        try:
            return db.recording_id(c, name)
        except LookupError as e:
            raise HTTPException(404, str(e)) from None

    def run(run_id: int, c=Depends(conn)) -> dict:
        try:
            return db.get_run(c, run_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from None

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/recordings")
    def recordings(c=Depends(conn)):
        return db.list_recordings(c)

    @app.get("/api/recordings/{name}/runs")
    def runs(rec: int = Depends(recording), c=Depends(conn)):
        return db.list_runs(c, rec)

    @app.get("/api/runs/{run_id}")
    def get_run(r: dict = Depends(run)):
        return r

    @app.get("/api/runs/{run_id}/mismatches")
    def mismatches(r: dict = Depends(run), c=Depends(conn), endpoint: str | None = None,
                   group: str | None = None, limit: int = Query(20, ge=1, le=200)):
        return db.mismatches(c, r["id"], [endpoint] if endpoint else None, group, limit)

    @app.get("/api/recordings/{name}/findings")
    def get_findings(rec: int = Depends(recording), c=Depends(conn)):
        target = c.execute("SELECT target FROM recordings WHERE id = %s", (rec,)).fetchone()
        return findings.scan_recording(c, (endpoints or {}).get(target["target"], []), rec)

    @app.post("/api/recordings/{name}/replays", status_code=202)
    def replay(body: ReplayIn, rec: int = Depends(recording), c=Depends(conn)):
        if enqueue is None:
            raise HTTPException(503, "no job queue configured")
        base = db.latest_baseline(c, rec)
        if base is None:
            raise HTTPException(409, "recording has no baseline yet")
        target = c.execute("SELECT target FROM recordings WHERE id = %s", (rec,)).fetchone()
        run_id = db.create_run(c, rec, ["new"], label=body.label, baseline=base)
        enqueue(run_id, body.start, target["target"])
        return {"run": run_id}

    return app


def default() -> FastAPI:
    from redis import Redis
    from rq import Queue

    # several targets share one store: PARITY_CONFIG=a/parity.yaml,b/parity.yaml
    paths = os.environ.get("PARITY_CONFIG", "parity.yaml").split(",")
    cfgs = {p: config.load(p) for p in paths}
    by_target = {c.target: p for p, c in cfgs.items()}
    queue = Queue("parity", connection=Redis.from_url(os.environ.get("REDIS_URL", "redis://")))

    def enqueue(run_id: int, start: bool, target: str):
        if target not in by_target:
            raise HTTPException(400, f"no config for target {target}")
        queue.enqueue(jobs.replay, by_target[target], run_id, start, job_timeout=1800)

    first = cfgs[paths[0]]
    return create_app(first.store, enqueue, {c.target: c.endpoints for c in cfgs.values()})
