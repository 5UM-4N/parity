import os
from collections.abc import Iterator

from fastapi import Depends, FastAPI, HTTPException, Query

from .. import config, db


def create_app(store: str) -> FastAPI:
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

    return app


def default() -> FastAPI:
    return create_app(config.load(os.environ.get("PARITY_CONFIG", "parity.yaml")).store)
