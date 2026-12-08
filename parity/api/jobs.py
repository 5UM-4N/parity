import subprocess

from .. import analyze, config, db, engine
from ..service import Service


def replay(config_path: str, run_id: int, start: bool = True) -> dict:
    cfg = config.load(config_path)
    with db.connect(cfg.store) as conn:
        try:
            if start:
                with Service(cfg):
                    engine.replay(cfg, run_id)
            else:
                engine.replay(cfg, run_id)
        except (subprocess.CalledProcessError, RuntimeError, TimeoutError) as e:
            db.finish_run(conn, run_id, {"error": str(e)}, status="failed")
            raise
        return analyze.analyze(conn, cfg, run_id)
