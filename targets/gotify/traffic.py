import base64
import random
from collections.abc import Callable
from dataclasses import dataclass

import httpx

SESSION_HEADER = "X-Parity-Session"
ADMIN = ("admin", "admin")
WORDS = ["backup", "deploy", "disk", "cron", "alert", "build", "nightly", "camera",
         "door", "printer", "router", "ups", "nas", "ci", "uptime"]


def basic(user: str, pw: str) -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def key(token: str) -> dict:
    return {"X-Gotify-Key": token}


@dataclass
class Client:
    http: httpx.Client
    session: str
    sent: int = 0

    def call(self, method: str, path: str, body=None, auth: dict | None = None):
        headers = {SESSION_HEADER: self.session, **(auth or {})}
        self.sent += 1
        resp = self.http.request(method, path, json=body, headers=headers)
        try:
            return resp.status_code, resp.json()
        except ValueError:
            return resp.status_code, None


@dataclass
class Sim:
    rng: random.Random
    c: Client

    def word(self) -> str:
        return self.rng.choice(WORDS)

    def app(self, auth=None) -> dict | None:
        body = {"name": f"{self.word()}-{self.rng.randint(1, 99)}"}
        if self.rng.random() < 0.5:
            body["description"] = f"{self.word()} {self.word()} notifications"
        if self.rng.random() < 0.3:
            body["defaultPriority"] = self.rng.randint(0, 10)
        auth = basic(*ADMIN) if auth is None else auth
        status, out = self.c.call("POST", "/application", body, auth)
        return out if status == 200 else None

    def client(self, auth=None) -> dict | None:
        status, out = self.c.call("POST", "/client", {"name": f"{self.word()}-phone"},
                                  basic(*ADMIN) if auth is None else auth)
        return out if status == 200 else None

    def publish(self, app: dict, n: int):
        for _ in range(n):
            body = {"message": f"{self.word()} {self.rng.choice(['ok', 'failed', 'done', 'slow'])}"}
            if self.rng.random() < 0.6:
                body["title"] = self.word().capitalize()
            if self.rng.random() < 0.5:
                body["priority"] = self.rng.randint(0, 10)
            if self.rng.random() < 0.15:
                body["extras"] = {"client::display": {"contentType": "text/markdown"}}
            if self.rng.random() < 0.3:
                self.c.call("POST", f"/message?token={app['token']}", body)
            else:
                self.c.call("POST", "/message", body, key(app["token"]))

    def read(self, auth: dict, n: int):
        for _ in range(n):
            q = self.rng.choice(["", "?limit=2", "?limit=5", "?limit=1&since=3", "?since=2"])
            self.c.call("GET", f"/message{q}", None, auth)


def flow_publisher(s: Sim):
    s.c.call("GET", "/health")
    apps = [a for a in (s.app() for _ in range(s.rng.randint(1, 3))) if a]
    for a in apps:
        s.publish(a, s.rng.randint(2, 6))
    s.c.call("GET", "/application", None, basic(*ADMIN))
    if apps:
        a = s.rng.choice(apps)
        body = {"name": a["name"] + "-renamed", "description": "moved"}
        s.c.call("PUT", f"/application/{a['id']}", body, basic(*ADMIN))
        s.c.call("GET", f"/application/{a['id']}/message?limit=3", None, basic(*ADMIN))


def flow_reader(s: Sim):
    app, cl = s.app(), s.client()
    if not app or not cl:
        return
    s.publish(app, s.rng.randint(4, 9))
    s.read(key(cl["token"]), s.rng.randint(2, 4))
    s.c.call("GET", f"/message?token={cl['token']}&limit=3")
    s.c.call("GET", "/client", None, key(cl["token"]))
    status, msgs = s.c.call("GET", "/message", None, key(cl["token"]))
    if status == 200 and msgs["messages"]:
        pick = s.rng.choice(msgs["messages"])["id"]
        s.c.call("DELETE", f"/message/{pick}", None, key(cl["token"]))
    if s.rng.random() < 0.5:
        s.c.call("DELETE", f"/application/{app['id']}/message", None, key(cl["token"]))
    else:
        s.c.call("DELETE", "/message", None, key(cl["token"]))
    s.read(key(cl["token"]), 1)
    s.c.call("PUT", f"/client/{cl['id']}", {"name": "renamed-phone"}, key(cl["token"]))
    if s.rng.random() < 0.4:
        s.c.call("DELETE", f"/client/{cl['id']}", None, basic(*ADMIN))
        s.c.call("GET", "/message", None, key(cl["token"]))


def flow_team(s: Sim):
    name = f"{s.word()}{s.rng.randint(10, 99)}"
    pw = f"pw-{name}"
    new_user = {"name": name, "pass": pw, "admin": False}
    status, user = s.c.call("POST", "/user", new_user, basic(*ADMIN))
    s.c.call("POST", "/user", new_user, basic(*ADMIN))
    s.c.call("GET", "/user", None, basic(*ADMIN))
    if status != 200:
        return
    me = basic(name, pw)
    s.c.call("GET", "/current/user", None, me)
    s.c.call("GET", "/user", None, me)
    app = s.app(me)
    if app:
        s.publish(app, s.rng.randint(1, 3))
        s.c.call("GET", "/message", None, me)
        s.c.call("GET", "/message", None, basic(*ADMIN))
        s.c.call("GET", f"/application/{app['id']}/message", None, basic(*ADMIN))
    if s.rng.random() < 0.5:
        s.c.call("POST", "/current/user/password", {"pass": pw + "2"}, me)
        s.c.call("GET", "/current/user", None, me)
        s.c.call("GET", "/current/user", None, basic(name, pw + "2"))
    if s.rng.random() < 0.5:
        s.c.call("DELETE", f"/user/{user['id']}", None, basic(*ADMIN))
        s.c.call("GET", "/current/user", None, me)


def flow_bad_inputs(s: Sim):
    s.c.call("GET", "/application")
    s.c.call("GET", "/application", None, basic("admin", "wrong"))
    s.c.call("POST", "/message", {"message": "x"}, key("Anotarealtoken"))
    s.c.call("POST", "/application", {}, basic(*ADMIN))
    app = s.app()
    if app:
        s.c.call("POST", "/message", {"title": "no text"}, key(app["token"]))
        s.c.call("GET", "/message", None, key(app["token"]))
    s.c.call("GET", f"/message?limit={s.rng.choice(['999', '0', 'abc'])}", None, basic(*ADMIN))
    s.c.call("PUT", "/application/999", {"name": "ghost"}, basic(*ADMIN))
    s.c.call("DELETE", "/message/999", None, basic(*ADMIN))
    s.c.call("DELETE", "/user/999", None, basic(*ADMIN))
    s.c.call("GET", "/nope", None, basic(*ADMIN))
    s.c.call("GET", "/version")


FLOWS: list[tuple[Callable[[Sim], None], float]] = [
    (flow_publisher, 0.3), (flow_reader, 0.35), (flow_team, 0.25), (flow_bad_inputs, 0.1),
]


def plan(seed: int, sessions: int) -> list[tuple[str, Callable[[Sim], None]]]:
    rng = random.Random(seed)
    funcs, weights = zip(*FLOWS, strict=True)
    picks = rng.choices(funcs, weights=weights, k=sessions)
    return [(f"s{i:03d}-{f.__name__.removeprefix('flow_')}", f) for i, f in enumerate(picks)]


def run(base_url: str, reset: Callable[[], None], seed: int = 7, sessions: int = 60,
        on_session: Callable[[str, int], None] | None = None) -> int:
    total = 0
    with httpx.Client(base_url=base_url, timeout=15) as http:
        for i, (name, flow) in enumerate(plan(seed, sessions)):
            reset()
            c = Client(http, name)
            flow(Sim(random.Random(seed * 1000 + i), c))
            total += c.sent
            if on_session:
                on_session(name, c.sent)
    return total
