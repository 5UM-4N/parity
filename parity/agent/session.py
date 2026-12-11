import subprocess
import time

from .. import analyze, db, engine, report
from ..config import Config
from ..service import Service
from .budget import Budget
from .docs import Docs
from .guard import fingerprints
from .loop import MODEL, Outcome, audit, run_group
from .tools import Toolbox
from .trace import Trace
from .workspace import Workspace


def toolbox(cfg: Config, conn, recording: str, service: Service) -> Toolbox:
    rec = db.recording_id(conn, recording)
    base = db.latest_baseline(conn, rec)
    if base is None:
        raise LookupError(f"no baseline for {recording}; run `parity baseline` first")

    def run_parity() -> dict:
        service.restart()
        run_id = db.create_run(conn, rec, ["new"], label="agent", baseline=base)
        try:
            engine.replay(cfg, run_id)
        except subprocess.CalledProcessError as e:
            db.finish_run(conn, run_id, {}, status="failed")
            raise RuntimeError(f"replay failed: {e}") from e
        return {**analyze.analyze(conn, cfg, run_id), "run": run_id}

    def mismatches(run: int, endpoints: list[str], limit: int) -> str:
        rows = db.mismatches(conn, run, endpoints, limit=limit)
        return "\n\n".join(report.mismatch_text(r) for r in rows) or "no mismatches"

    return Toolbox(Workspace(cfg.old_src, cfg.new_src), fingerprints(db.request_bodies(conn, rec)),
                   cfg.groups, run_parity, mismatches,
                   docs=Docs(cfg.docs, cfg.root) if cfg.docs else None)


def port(cfg: Config, conn, recording: str, groups: list[str], llm, max_usd: float,
         max_steps: int, target: float = 1.0, log=print) -> list[Outcome]:
    trace = Trace(cfg.root / ".parity" / "traces" / f"agent-{int(time.time())}.jsonl")
    budget = Budget(getattr(llm, "model", MODEL), max_usd=max_usd, max_steps=max_steps)
    outcomes = []
    with Service(cfg) as service:
        box = toolbox(cfg, conn, recording, service)
        start = box.run_parity()
        log(f"starting parity {report.pct(start['parity'])} (run {start['run']})")
        for group in groups:
            current = start["groups"].get(group, {}).get("parity")
            if current is not None and current >= target:
                log(f"{group}: already {report.pct(current)}, skipping")
                continue
            log(f"{group}: porting from {report.pct(current)}")
            out = run_group(llm, box, budget, trace, group, target)
            outcomes.append(out)
            log(f"{group}: {out.status} at {report.pct(out.parity)}, "
                f"${budget.usd:.2f} spent so far")
            if out.status in ("budget", "refused"):
                break
        if cheats := audit(box):
            trace.log("audit", found=cheats)
            log(f"WARNING: hard-coded recorded values in {', '.join(cheats)}")
    trace.log("done", usd=budget.usd, steps=budget.steps)
    trace.close()
    log(f"trace: {trace.path}")
    return outcomes
