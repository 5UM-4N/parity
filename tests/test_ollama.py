from itertools import count
from types import SimpleNamespace

from parity.agent.ollama import messages, reply, tools
from parity.agent.tools import SCHEMAS


def test_tools_use_function_format():
    out = tools(SCHEMAS)
    assert out[0]["type"] == "function"
    assert out[0]["function"]["parameters"]["required"] == ["path"]


def test_messages_map_tool_calls_and_results():
    use = SimpleNamespace(type="tool_use", id="call_1", name="read_file", input={"path": "old/a"})
    text = SimpleNamespace(type="text", text="reading")
    history = [
        {"role": "user", "content": "port tags"},
        {"role": "assistant", "content": [text, use]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "call_1",
                                      "content": "file body", "is_error": False}]},
    ]
    out = messages("sys", history)
    assert [m["role"] for m in out] == ["system", "user", "assistant", "tool"]
    assert out[2]["tool_calls"] == [{"function": {"name": "read_file",
                                                  "arguments": {"path": "old/a"}}}]
    assert out[3] == {"role": "tool", "tool_name": "read_file", "content": "file body"}


def test_reply_builds_blocks():
    data = {"message": {"content": "ok", "tool_calls": [
        {"function": {"name": "list_files", "arguments": '{"path": "new"}'}}]},
        "done_reason": "stop", "prompt_eval_count": 10, "eval_count": 5}
    msg = reply(data, count(1))
    assert msg.stop_reason == "tool_use"
    assert msg.content[1].input == {"path": "new"}
    assert msg.usage.input_tokens == 10


def test_reply_marks_length_cutoff():
    msg = reply({"message": {"content": "abc"}, "done_reason": "length"}, count(1))
    assert msg.stop_reason == "max_tokens"
