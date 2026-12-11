import json
import signal
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from parity import analyze, config, db, engine
from tests.test_deps import free_port


def items_server(bad_name: bool):
    class H(BaseHTTPRequestHandler):
        def reply(self, obj):
            body = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            self.reply({"id": 1, "name": "cup"})

        def do_GET(self):
            self.reply({"id": 1, "name": "CUP" if bad_name else "cup"})

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_shadow_compares_live_traffic(tmp_path, pg_url, conn):
    old, new = items_server(False), items_server(True)
    (tmp_path / "parity.yaml").write_text(f"""
target: t
store: {pg_url}
endpoints: ["POST /items", "GET /items/:id"]
old: {{url: "http://127.0.0.1:{old.server_port}", src: .}}
new: {{url: "http://127.0.0.1:{new.server_port}", src: .}}
""")
    cfg = config.load(tmp_path / "parity.yaml")
    rec = db.create_recording(conn, "live", "t")
    run = db.create_run(conn, rec, ["old", "new"], label="shadow")
    port = free_port()
    proc = engine.start_recorder(cfg, "live", f"127.0.0.1:{port}",
                                 ["-shadow-run", str(run), "-shadow", f"new={cfg.new_url}"])
    try:
        engine.wait_port("127.0.0.1", port)
        for method, path in (("POST", "/items"), ("GET", "/items/1"), ("GET", "/items/1")):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                         headers={"X-Parity-Session": "u1"})
            assert json.loads(urllib.request.urlopen(req).read())["id"] == 1
    finally:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=30)

    s = analyze.analyze(conn, cfg, run)
    # writes are not mirrored by default, so the POST is left out of the score
    assert "POST /items" not in s["endpoints"]
    assert s["endpoints"]["GET /items/:id"]["mismatch"] == 2
    diffs = db.mismatches(conn, run, ["GET /items/:id"])[0]["diffs"]
    assert [d["path"] for d in diffs] == ["$.name"]
