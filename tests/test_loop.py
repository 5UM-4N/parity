from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest

from parity.agent.budget import Budget
from parity.agent.loop import audit, run_group
from parity.agent.tools import Toolbox
from parity.agent.trace import Trace, read
from parity.agent.workspace import Workspace

GROUPS = {"tags": ["GET /api/tags"]}


@dataclass
class Block:
    type: str
    text: str = ""
    name: str = ""
    input: dict = field(default_factory=dict)
    id: str = ""


def use(name, **args):
    return Block("tool_use", name=name, input=args, id=f"tu_{name}")


def reply(*blocks, stop="tool_use"):
    return SimpleNamespace(content=list(blocks), stop_reason=stop,
                           usage=SimpleNamespace(input_tokens=1000, output_tokens=500))


class FakeLLM:
    def __init__(self, script):
        self.script = list(script)
        self.seen = []

    def __call__(self, system, tools, messages):
        self.seen.append(list(messages))
        return self.script.pop(0)


def summary(run, parity):
    c = {"match": 1, "mismatch": 0, "parity": parity}
    return {"run": run, "parity": parity, "totals": c, "endpoints": {"GET /api/tags": c},
            "groups": {"tags": c}}


@pytest.fixture
def env(tmp_path):
    (tmp_path / "old").mkdir()
    (tmp_path / "old/tags.ts").write_text("router.get('/tags', ...)")
    (tmp_path / "new").mkdir()
    runs = iter([summary(1, 0.0), summary(2, 1.0)])
    box = Toolbox(Workspace(tmp_path / "old", tmp_path / "new"), {"dragons-and-tea"}, GROUPS,
                  run_parity=lambda: next(runs), mismatches=lambda r, e, n: "#1 GET /api/tags")
    trace = Trace(tmp_path / "trace.jsonl")
    return box, trace, tmp_path


def budget(**kw):
    return Budget("claude-opus-5-5", **{"max_usd": 5, "max_steps": 20, **kw})


def test_reaches_target(env):
    box, trace, tmp = env
    llm = FakeLLM([
        reply(use("read_file", path="old/tags.ts")),
        reply(use("write_file", path="new/app/tags.py", content="TAGS = 1"),
              use("run_parity", group="tags")),
        reply(use("get_mismatches", endpoint="", limit=5)),
        reply(use("write_file", path="new/app/tags.py", content="TAGS = 2"),
              use("run_parity", group="tags")),
    ])
    out = run_group(llm, box, budget(), trace, "tags")
    assert out.status == "done" and out.parity == 1.0 and out.runs == [1, 2]
    assert out.steps == 4 and out.usd == pytest.approx(4 * 0.014)
    assert (tmp / "new/app/tags.py").read_text() == "TAGS = 2"
    results = llm.seen[2][-1]["content"]
    assert [r["is_error"] for r in results] == [False, False]
    assert "run 1" in results[1]["content"]
    trace.close()
    assert [e["event"] for e in read(tmp / "trace.jsonl")][0] == "start"


def test_finishes_on_end_turn(env):
    box, trace, _ = env
    llm = FakeLLM([reply(Block("text", text="cannot fix the rest"), stop="end_turn")])
    out = run_group(llm, box, budget(), trace, "tags")
    assert out.status == "finished" and out.note == "cannot fix the rest" and out.parity is None


def test_budget_stops_loop(env):
    box, trace, _ = env
    llm = FakeLLM([reply(use("list_files", path="new"))] * 5)
    out = run_group(llm, box, budget(max_steps=2), trace, "tags")
    assert out.status == "budget" and out.steps == 2


def test_refusal(env):
    box, trace, _ = env
    out = run_group(FakeLLM([reply(stop="refusal")]), box, budget(), trace, "tags")
    assert out.status == "refused"


def test_cut_off_tool_use_gets_error_result(env):
    box, trace, _ = env
    llm = FakeLLM([
        reply(use("write_file", path="new/a.py", content="x"), stop="max_tokens"),
        reply(stop="end_turn"),
    ])
    run_group(llm, box, budget(), trace, "tags")
    result = llm.seen[1][-1]["content"][0]
    assert result["is_error"] and "cut off" in result["content"]
    assert not (box.ws.roots["new"] / "a.py").exists()


def test_bad_tool_input_is_reported(env):
    box, trace, _ = env
    llm = FakeLLM([reply(use("read_file")), reply(stop="end_turn")])
    run_group(llm, box, budget(), trace, "tags")
    assert llm.seen[1][-1]["content"][0]["content"] == "path must be a string"


def test_audit(env):
    box, _, tmp = env
    (tmp / "new/ok.py").write_text("x = 1")
    (tmp / "new/cheat.py").write_text("T = 'dragons-and-tea'")
    assert audit(box) == {"new/cheat.py": ["dragons-and-tea"]}
