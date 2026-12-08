from parity.agent.trace import Trace, read


def test_trace_roundtrip(tmp_path):
    path = tmp_path / "traces/run.jsonl"
    t = Trace(path)
    t.log("tool", name="read_file", path="old/app.ts")
    t.log("cost", usd=0.12)
    t.close()
    events = read(path)
    assert [e["event"] for e in events] == ["tool", "cost"]
    assert events[0]["path"] == "old/app.ts"
    assert "t" in events[1]
