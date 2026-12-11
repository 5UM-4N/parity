import os
import signal
import subprocess
from pathlib import Path

import pytest

from parity import analyze, config, db, engine
from tests.test_deps import free_port

pytestmark = pytest.mark.skipif(not os.environ.get("PARITY_REAL"),
                                reason="set PARITY_REAL=1 (builds examples/, fetches grpc-go)")

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture(scope="module")
def bins(tmp_path_factory):
    out = tmp_path_factory.mktemp("bin")
    for pkg in ("grpc/server", "grpc/client", "stream/server", "stream/client"):
        subprocess.run(["go", "build", "-o", str(out / pkg.replace("/", "-")), f"./{pkg}"],
                       cwd=EXAMPLES, check=True)
    return out


def serve(bins, kind, *flags):
    port = free_port()
    proc = subprocess.Popen([str(bins / f"{kind}-server"), "-listen", f"127.0.0.1:{port}", *flags])
    engine.wait_port("127.0.0.1", port)
    return proc, f"http://127.0.0.1:{port}"


def runs(tmp_path, pg_url, conn, bins, kind, broken):
    old, old_url = serve(bins, kind)
    new, new_url = serve(bins, kind, *(["-broken"] if broken else []))
    (tmp_path / "parity.yaml").write_text(f"""
target: {kind}
store: {pg_url}
old: {{url: "{old_url}", src: ., reset_cmd: "true"}}
new: {{url: "{new_url}", src: ., reset_cmd: "true"}}
""")
    cfg = config.load(tmp_path / "parity.yaml")
    port = free_port()
    rec = engine.start_recorder(cfg, "real", f"127.0.0.1:{port}")
    try:
        engine.wait_port("127.0.0.1", port)
        subprocess.run([str(bins / f"{kind}-client"), "-addr", f"127.0.0.1:{port}"], check=True,
                       timeout=60)
    finally:
        rec.send_signal(signal.SIGINT)
        rec.wait(timeout=30)
    try:
        rid = db.recording_id(conn, "real")
        base = db.create_run(conn, rid, ["old", "old2"])
        engine.replay(cfg, base)
        baseline = analyze.analyze(conn, cfg, base)
        run = db.create_run(conn, rid, ["new"], baseline=base)
        engine.replay(cfg, run)
        return baseline, analyze.analyze(conn, cfg, run), run
    finally:
        old.kill()
        new.kill()


@pytest.mark.parametrize("broken", [False, True])
def test_grpc_health_service(tmp_path, pg_url, conn, bins, broken):
    baseline, s, run = runs(tmp_path, pg_url, conn, bins, "grpc", broken)
    ep = "POST /grpc.health.v1.Health/Check"
    assert baseline["parity"] == 1.0 and baseline["endpoints"][ep]["match"] == 9
    if not broken:
        assert s["parity"] == 1.0
        return
    # only the "orders" check differs: 3 sessions, status field 1
    assert s["endpoints"][ep]["mismatch"] == 3
    paths = {d["path"] for row in db.mismatches(conn, run, [ep]) for d in row["diffs"]}
    assert paths == {"$.$grpc.messages[0].1"}


@pytest.mark.parametrize("broken", [False, True])
def test_websocket_and_sse(tmp_path, pg_url, conn, bins, broken):
    baseline, s, run = runs(tmp_path, pg_url, conn, bins, "stream", broken)
    # the timestamp in each echo is old-vs-old noise, learned by the baseline
    assert baseline["parity"] == 1.0
    if not broken:
        assert s["parity"] == 1.0
        return
    assert s["endpoints"]["GET /chat"]["mismatch"] == 3
    assert s["endpoints"]["GET /events"]["mismatch"] == 3
    paths = {d["path"] for row in db.mismatches(conn, run) for d in row["diffs"]}
    assert paths == {"$.$ws[0].text.echo", "$.$ws[1].text.echo", "$.$ws[2].text.echo",
                     "$.$events[2].data.total"}
