import random
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx
import psycopg

SESSION_HEADER = "X-Parity-Session"
DEMO_USERS = ["ada", "grace", "linus"]
DEMO_PASSWORD = "demo-password"
SEED_SLUGS = [
    "Analytical-Engine-notes-1", "On-loops-1", "Compilers-for-everyone-2",
    "Finding-the-first-bug-2", "Just-a-hobby-3", "Patches-welcome-3",
]
SEED_TAGS = ["engines", "compilers", "linux", "history", "testing"]
WORDS = ["parity", "replay", "legacy", "port", "shadow", "diff", "noise", "token",
         "schema", "cursor", "lambda", "kernel", "packet", "buffer", "vector"]


@dataclass
class Client:
    http: httpx.Client
    session: str
    token: str | None = None
    sent: int = 0

    def call(self, method: str, path: str, body=None, auth: bool = True, token: str | None = None):
        headers = {SESSION_HEADER: self.session}
        tok = token or (self.token if auth else None)
        if tok:
            headers["Authorization"] = f"Token {tok}"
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
    me: dict = field(default_factory=dict)
    my_slugs: list[str] = field(default_factory=list)

    def word(self) -> str:
        return self.rng.choice(WORDS)

    def title(self) -> str:
        return " ".join(self.word().capitalize() for _ in range(self.rng.randint(2, 4)))

    def any_slug(self) -> str:
        return self.rng.choice(SEED_SLUGS + self.my_slugs)

    def register(self, name: str | None = None):
        name = name or f"{self.word()}{self.rng.randint(10, 999)}"
        status, body = self.c.call("POST", "/api/users", {"user": {
            "username": name, "email": f"{name}@example.com", "password": f"pw-{name}"}})
        if status in (200, 201) and body:
            self.c.token = body["user"]["token"]
            self.me = {"username": name, "email": f"{name}@example.com", "password": f"pw-{name}"}

    def login_demo(self, who: str | None = None):
        who = who or self.rng.choice(DEMO_USERS)
        status, body = self.c.call("POST", "/api/users/login", {"user": {
            "email": f"{who}@demo.io", "password": DEMO_PASSWORD}})
        if status == 200 and body:
            self.c.token = body["user"]["token"]
            self.me = {"username": who, "email": f"{who}@demo.io", "password": DEMO_PASSWORD}

    def browse(self, n: int):
        for _ in range(n):
            pick = self.rng.random()
            if pick < 0.3:
                q = self.rng.choice([
                    "", "?limit=2", "?limit=3&offset=2", f"?tag={self.rng.choice(SEED_TAGS)}",
                    f"?author={self.rng.choice(DEMO_USERS)}",
                    f"?favorited={self.rng.choice(DEMO_USERS)}",
                ])
                self.c.call("GET", f"/api/articles{q}")
            elif pick < 0.55:
                self.c.call("GET", f"/api/articles/{self.any_slug()}")
            elif pick < 0.75:
                self.c.call("GET", f"/api/articles/{self.any_slug()}/comments")
            elif pick < 0.9:
                self.c.call("GET", f"/api/profiles/{self.rng.choice(DEMO_USERS)}")
            else:
                self.c.call("GET", "/api/tags")

    def write_article(self):
        tags = self.rng.sample(SEED_TAGS + ["fresh", "new"], self.rng.randint(0, 3))
        status, body = self.c.call("POST", "/api/articles", {"article": {
            "title": self.title(), "description": f"about {self.word()}",
            "body": " ".join(self.word() for _ in range(12)), "tagList": tags}})
        if status in (200, 201) and body:
            self.my_slugs.append(body["article"]["slug"])

    def edit_article(self):
        if self.my_slugs:
            slug = self.my_slugs[-1]
            change = self.rng.choice([{"body": "edited body"}, {"description": "edited"},
                                      {"title": self.title()}])
            status, body = self.c.call("PUT", f"/api/articles/{slug}", {"article": change})
            if status == 200 and body:
                self.my_slugs[-1] = body["article"]["slug"]

    def comment_cycle(self):
        slug = self.any_slug()
        status, body = self.c.call("POST", f"/api/articles/{slug}/comments",
                                   {"comment": {"body": f"nice {self.word()}"}})
        self.c.call("GET", f"/api/articles/{slug}/comments")
        if status in (200, 201) and body and self.rng.random() < 0.6:
            self.c.call("DELETE", f"/api/articles/{slug}/comments/{body['comment']['id']}")

    def social(self):
        other = self.rng.choice([u for u in DEMO_USERS if u != self.me.get("username")])
        self.c.call("POST", f"/api/profiles/{other}/follow")
        self.c.call("GET", "/api/articles/feed")
        self.c.call("GET", "/api/articles/feed?limit=1")
        if self.rng.random() < 0.5:
            self.c.call("DELETE", f"/api/profiles/{other}/follow")
        slug = self.rng.choice(SEED_SLUGS)
        self.c.call("POST", f"/api/articles/{slug}/favorite")
        self.c.call("GET", f"/api/articles/{slug}")
        if self.rng.random() < 0.5:
            self.c.call("DELETE", f"/api/articles/{slug}/favorite")

    def account(self):
        self.c.call("GET", "/api/user")
        self.c.call("PUT", "/api/user", {"user": {"bio": f"I like {self.word()}",
                                                  "image": "https://img.example/a.png"}})
        self.c.call("GET", f"/api/profiles/{self.me.get('username', 'ada')}")
        if self.me:
            self.c.call("POST", "/api/users/login", {"user": {
                "email": self.me["email"], "password": self.me["password"]}})


def flow_reader(s: Sim):
    s.browse(s.rng.randint(12, 30))


def flow_new_author(s: Sim):
    s.register()
    s.account()
    for _ in range(s.rng.randint(1, 3)):
        s.write_article()
    s.edit_article()
    s.c.call("GET", f"/api/articles?author={s.me.get('username', 'ada')}")
    s.comment_cycle()
    s.social()
    s.browse(s.rng.randint(3, 8))
    if s.my_slugs and s.rng.random() < 0.5:
        s.c.call("DELETE", f"/api/articles/{s.my_slugs.pop()}")


def flow_demo_user(s: Sim):
    s.login_demo()
    s.c.call("GET", "/api/user")
    s.social()
    s.comment_cycle()
    s.comment_cycle()
    s.browse(s.rng.randint(4, 10))
    s.c.call("GET", "/api/tags")


def flow_bad_inputs(s: Sim):
    c = s.c
    c.call("POST", "/api/users", {"user": {"username": "", "email": "x@x.io", "password": "p"}})
    c.call("POST", "/api/users", {"user": {"email": "nouser@x.io", "password": "p"}})
    c.call("POST", "/api/users", {"user": {"username": "ada", "email": "ada@demo.io",
                                           "password": "p"}})
    c.call("POST", "/api/users/login", {"user": {"email": "ada@demo.io", "password": "wrong"}})
    c.call("POST", "/api/users/login", {"user": {"email": "ghost@demo.io", "password": "x"}})
    c.call("GET", "/api/user", auth=False)
    c.call("GET", "/api/user", token="not.a.realtoken")
    c.call("GET", "/api/articles/does-not-exist-99")
    c.call("GET", "/api/profiles/ghost-user")
    c.call("POST", "/api/articles", {"article": {"title": "no auth"}}, auth=False)
    s.login_demo("grace")
    c.call("POST", "/api/articles", {"article": {"description": "missing title"}})
    c.call("PUT", f"/api/articles/{SEED_SLUGS[0]}", {"article": {"body": "not mine"}})
    c.call("DELETE", f"/api/articles/{SEED_SLUGS[4]}")
    c.call("POST", f"/api/articles/{SEED_SLUGS[0]}/comments", {"comment": {}})
    c.call("DELETE", f"/api/articles/{SEED_SLUGS[0]}/comments/999")
    c.call("POST", "/api/articles/does-not-exist-99/favorite")
    c.call("GET", f"/api/articles?limit={s.rng.choice(['abc', '-1', '0'])}")


FLOWS: list[tuple[Callable[[Sim], None], float]] = [
    (flow_reader, 0.3), (flow_new_author, 0.35), (flow_demo_user, 0.25), (flow_bad_inputs, 0.1),
]


def plan(seed: int, sessions: int) -> list[tuple[str, Callable[[Sim], None]]]:
    rng = random.Random(seed)
    funcs, weights = zip(*FLOWS, strict=True)
    picks = rng.choices(funcs, weights=weights, k=sessions)
    return [(f"s{i:03d}-{f.__name__.removeprefix('flow_')}", f) for i, f in enumerate(picks)]


def reset(db_url: str, sql: str):
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute(sql)


def run(base_url: str, db_url: str, reset_sql: str, seed: int = 7, sessions: int = 90,
        on_session: Callable[[str, int], None] | None = None) -> int:
    total = 0
    with httpx.Client(base_url=base_url, timeout=15) as http:
        for i, (name, flow) in enumerate(plan(seed, sessions)):
            reset(db_url, reset_sql)
            c = Client(http, name)
            flow(Sim(random.Random(seed * 1000 + i), c))
            total += c.sent
            if on_session:
                on_session(name, c.sent)
    return total
