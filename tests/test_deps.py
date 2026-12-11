import socket
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from parity import config, db, engine


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Rates(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):
        Rates.hits += 1
        body = f'{{"usd": {Rates.hits}}}'.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_record_outside_calls_then_mock(tmp_path, pg_url, conn):
    real = HTTPServer(("127.0.0.1", 0), Rates)
    threading.Thread(target=real.serve_forever, daemon=True).start()
    listen = f"127.0.0.1:{free_port()}"
    (tmp_path / "parity.yaml").write_text(f"""
target: t
store: {pg_url}
old: {{url: "http://x", src: .}}
new: {{url: "http://x", src: .}}
deps:
  - {{name: rates, listen: "{listen}", url: "http://127.0.0.1:{real.server_port}"}}
""")
    cfg = config.load(tmp_path / "parity.yaml")
    with engine.deps(cfg, "record", ["-recording", "r1"]):
        urllib.request.urlopen(f"http://{listen}/latest?base=eur").read()
    real.shutdown()

    run = db.create_run(conn, db.recording_id(conn, "r1"), ["old"])
    with engine.deps(cfg, "mock", ["-run", str(run)]):
        got = urllib.request.urlopen(f"http://{listen}/latest?base=eur").read()
    assert got == b'{"usd": 1}' and Rates.hits == 1
