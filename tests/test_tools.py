import pytest

from parity.agent.tools import SCHEMAS, Toolbox, validate
from parity.agent.workspace import Workspace

GROUPS = {"tags": ["GET /api/tags"], "users": ["GET /api/user"]}


def summary(run, parity):
    c = {"match": int(parity * 10), "mismatch": 10 - int(parity * 10), "parity": parity}
    return {"run": run, "parity": parity, "totals": c,
            "endpoints": {"GET /api/tags": c, "GET /api/user": c},
            "groups": {"tags": c, "users": c}}


@pytest.fixture
def box(tmp_path):
    (tmp_path / "old").mkdir()
    (tmp_path / "new").mkdir()
    runs = iter([summary(7, 0.5), summary(8, 1.0)])
    calls = []

    def mismatches(run, eps, limit):
        calls.append((run, eps, limit))
        return "#1 GET /api/tags"

    b = Toolbox(Workspace(tmp_path / "old", tmp_path / "new"), {"reader-3@example.com"},
                GROUPS, run_parity=lambda: next(runs), mismatches=mismatches)
    b.calls = calls
    return b


def test_schemas_are_strict():
    for s in SCHEMAS:
        assert s["strict"] and s["input_schema"]["additionalProperties"] is False


def test_validate():
    assert validate("read_file", {"path": "new/a"}) is None
    assert validate("read_file", {}) == "path must be a string"
    assert validate("get_mismatches", {"endpoint": "", "limit": "5"}) == "limit must be a integer"
    assert validate("rm", {}) == "unknown tool rm"


def test_write_and_read(box):
    out, err = box.call("write_file", {"path": "new/app/tags.py", "content": "x = 1"})
    assert not err and "wrote 5" in out
    assert box.call("read_file", {"path": "new/app/tags.py"}) == ("x = 1", False)


def test_write_rejects_cheating(box):
    out, err = box.call("write_file", {"path": "new/a.py", "content": 'E = "reader-3@example.com"'})
    assert err and "hard-codes" in out
    assert box.call("list_files", {"path": "new"}) == ("(empty)", False)


def test_mismatches_need_a_run(box):
    out, err = box.call("get_mismatches", {"endpoint": "", "limit": 5})
    assert err and "run_parity first" in out


def test_run_then_mismatches(box):
    out, err = box.call("run_parity", {"group": "tags"})
    assert not err and "run 7" in out and "GET /api/tags" in out and "GET /api/user" not in out
    box.call("get_mismatches", {"endpoint": "", "limit": 99})
    assert box.calls == [(7, ["GET /api/tags"], 20)]
    out, err = box.call("get_mismatches", {"endpoint": "/api/tags", "limit": 5})
    assert err and "one of GET /api/tags" in out
    box.call("run_parity", {"group": "tags"})
    assert [h["parity"] for h in box.history] == [0.5, 1.0]


def test_unknown_group(box):
    out, err = box.call("run_parity", {"group": "nope"})
    assert err and "unknown group" in out
