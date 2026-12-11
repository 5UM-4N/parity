from collections import defaultdict

from . import db
from .config import Accept, Config
from .differ import Difference, Rules, compare
from .jsonpath import matches
from .noise import NoiseModel
from .normalize import Response, normalize
from .routes import Router

MATCH, MISMATCH, FLAKY, ERROR, ACCEPTED = "match", "mismatch", "flaky", "error", "accepted"


def to_norm(row: dict, keep_headers: list[str]):
    return normalize(Response(row["status"], row["headers"], bytes(row["body"])), keep_headers)


def learn_noise(conn, baseline: int, router: Router, keep_headers: list[str]):
    model = NoiseModel()
    unstable: set[int] = set()
    run = db.get_run(conn, baseline)
    if "old2" not in run["sides"]:
        return model, unstable
    old, old2 = db.replays(conn, baseline, "old"), db.replays(conn, baseline, "old2")
    rec = run["recording_id"]
    urls = {r["id"]: (r["method"], r["url"], bytes(r["body"])) for r in db.requests(conn, rec)}
    for rid, a in old.items():
        b = old2.get(rid)
        if b is None or a["error"] or b["error"]:
            unstable.add(rid)
            continue
        ep = router.match(*urls[rid])
        if not model.learn(ep, compare(to_norm(a, keep_headers), to_norm(b, keep_headers))):
            unstable.add(rid)
    return model, unstable


def accepted(endpoint: str, d: Difference, accept: list[Accept], rid: int | None = None) -> bool:
    return any(a.endpoint == endpoint and a.kind == d.kind
               and (a.path is None or matches(a.path, d.path))
               and (a.requests is None or rid in a.requests) for a in accept)


def judge(old: dict | None, new: dict | None, endpoint: str, model: NoiseModel,
          rules: Rules, keep_headers: list[str],
          accept: list[Accept] = (), rid: int | None = None) -> tuple[str, list[Difference]]:
    if old is None or old["error"]:
        return ERROR, []
    if new is None:
        return MISMATCH, [Difference("error", (), None, "no replay for new side")]
    if new["error"]:
        return MISMATCH, [Difference("error", (), None, new["error"])]
    diffs = compare(to_norm(old, keep_headers), to_norm(new, keep_headers), rules)
    diffs = model.filter(endpoint, diffs)
    if not diffs:
        return MATCH, []
    if all(accepted(endpoint, d, accept, rid) for d in diffs):
        return ACCEPTED, diffs
    return MISMATCH, [d for d in diffs if not accepted(endpoint, d, accept, rid)]


def analyze(conn, cfg: Config, run_id: int) -> dict:
    run = db.get_run(conn, run_id)
    baseline = run_id if "old2" in run["sides"] else run["baseline_run"]
    # a live shadow run without a second old copy is scored without noise learning
    if baseline is None and "old" in run["sides"]:
        baseline = run_id
    if baseline is None:
        raise ValueError(f"run {run_id} has no old/old2 baseline to learn noise from")

    router = Router(cfg.endpoints, cfg.graphql)
    keep = cfg.compare.headers
    rules = Rules(cfg.compare.ignore, cfg.compare.unordered)
    model, unstable = learn_noise(conn, baseline, router, keep)

    old = db.replays(conn, baseline, "old")
    # a baseline run scores old against itself, which shows how stable the service is
    new = db.replays(conn, run_id, "new" if "new" in run["sides"] else "old2")
    rows = []
    for req in db.requests(conn, run["recording_id"]):
        # a shadow run leaves requests it did not mirror (e.g. writes) without replays
        if req["id"] not in old and req["id"] not in new:
            continue
        ep = router.match(req["method"], req["url"], bytes(req["body"]))
        grp = cfg.group_of(ep) or "other"
        if req["id"] in unstable:
            verdict, diffs = FLAKY, []
        else:
            verdict, diffs = judge(old.get(req["id"]), new.get(req["id"]), ep, model, rules, keep,
                                   cfg.accept, req["id"])
        rows.append((req["id"], ep, grp, verdict, [d.to_dict() for d in diffs]))

    db.save_results(conn, run_id, rows)
    summary = summarize(rows)
    summary["noise"] = model.to_dict()
    db.finish_run(conn, run_id, summary)
    return summary


def summarize(rows: list[tuple]) -> dict:
    by_ep: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    by_grp: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    totals: dict[str, int] = defaultdict(int)
    for _, ep, grp, verdict, _ in rows:
        for bucket in (by_ep[ep], by_grp[grp], totals):
            bucket[verdict] += 1

    def score(c):
        good = c.get(MATCH, 0) + c.get(ACCEPTED, 0)
        judged = good + c.get(MISMATCH, 0)
        return round(good / judged, 4) if judged else None

    return {
        "parity": score(totals),
        "totals": dict(totals),
        "endpoints": {k: {**v, "parity": score(v)} for k, v in sorted(by_ep.items())},
        "groups": {k: {**v, "parity": score(v)} for k, v in sorted(by_grp.items())},
    }
