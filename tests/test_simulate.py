import random

import httpx

from parity import simulate


def test_plan_is_deterministic_and_mixed():
    a = [name for name, _ in simulate.plan(7, 40)]
    assert a == [name for name, _ in simulate.plan(7, 40)]
    assert a != [name for name, _ in simulate.plan(8, 40)]
    assert {n.split("-", 1)[1] for n in a} == {"reader", "new_author", "demo_user", "bad_inputs"}


def test_client_sends_session_and_token():
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        if req.url.path == "/api/users":
            return httpx.Response(201, json={"user": {"token": "tok-123456"}})
        return httpx.Response(200, json={})

    http = httpx.Client(base_url="http://t", transport=httpx.MockTransport(handler))
    sim = simulate.Sim(random.Random(1), simulate.Client(http, "s001"))
    sim.register("tester42")
    sim.c.call("GET", "/api/user")
    sim.c.call("GET", "/api/user", auth=False)

    assert all(r.headers[simulate.SESSION_HEADER] == "s001" for r in seen)
    assert seen[1].headers["authorization"] == "Token tok-123456"
    assert "authorization" not in seen[2].headers
    assert sim.c.sent == 3
