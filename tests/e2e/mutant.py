import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

UPSTREAM = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:3101"
client = httpx.Client(base_url=UPSTREAM, timeout=15)


def mutate(method: str, path: str, status: int, body):
    if method == "GET" and path == "/api/user" and status == 200:
        body["user"].pop("bio", None)
    elif method == "GET" and re.fullmatch(r"/api/articles/(?!feed$)[^/]+", path) and status == 200:
        a = body["article"]
        a["createdAt"] = a["createdAt"].split(".")[0] + "Z"
    elif method == "GET" and path == "/api/tags":
        body["tags"] = list(reversed(body["tags"]))
    elif method == "POST" and path == "/api/users/login" and status == 403:
        status = 401
    return status, body


class Handler(BaseHTTPRequestHandler):
    def _proxy(self):
        length = int(self.headers.get("content-length") or 0)
        data = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() not in ("host", "content-length", "connection")}
        r = client.request(self.command, self.path, content=data, headers=headers)
        status, raw = r.status_code, r.content
        if raw and r.headers.get("content-type", "").startswith("application/json"):
            status, body = mutate(self.command, self.path.split("?")[0], status, r.json())
            raw = json.dumps(body).encode()
        self.send_response(status)
        for k, v in r.headers.items():
            if k.lower() not in ("content-length", "transfer-encoding", "connection"):
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = do_PUT = do_DELETE = _proxy

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
