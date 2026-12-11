import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from parity import analyze, config, db, engine


def store_server(path, shout: bool):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            name = self.rfile.read(int(self.headers["Content-Length"])).decode()
            rows = json.loads(path.read_text()) if path.exists() else []
            rows.append({"name": name.upper() if shout else name})
            path.write_text(json.dumps(rows))
            self.send_response(201)
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_state_step_catches_bad_writes(tmp_path, pg_url, conn):
    old = store_server(tmp_path / "old.json", shout=False)
    new = store_server(tmp_path / "new.json", shout=True)
    (tmp_path / "parity.yaml").write_text(f"""
target: t
store: {pg_url}
endpoints: ["POST /users"]
old: {{url: "http://127.0.0.1:{old.server_port}", src: ., reset_cmd: rm -f old.json,
       state: cat old.json}}
new: {{url: "http://127.0.0.1:{new.server_port}", src: ., reset_cmd: rm -f new.json,
       state: cat new.json}}
""")
    cfg = config.load(tmp_path / "parity.yaml")
    rec = db.create_recording(conn, "r", "t")
    db.save_exchanges(conn, rec, [
        {"session": s, "seq": 0, "method": "POST", "url": "/users", "headers": {}, "body": b"ann",
         "status": 201, "resp_headers": {}, "resp_body": b'{"ok": true}'} for s in ("a", "b")])
    assert db.add_state_steps(conn, rec) == 2
    assert db.add_state_steps(conn, rec) == 0

    base = db.create_run(conn, rec, ["old", "old2"])
    engine.replay(cfg, base)
    assert analyze.analyze(conn, cfg, base)["parity"] == 1.0
    run = db.create_run(conn, rec, ["new"], baseline=base)
    engine.replay(cfg, run)
    s = analyze.analyze(conn, cfg, run)
    assert s["endpoints"]["POST /users"]["parity"] == 1.0
    assert s["endpoints"]["STATE /db"]["mismatch"] == 2
