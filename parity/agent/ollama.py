import json
import urllib.request
from itertools import count
from types import SimpleNamespace

URL = "http://localhost:11434/api/chat"


def tools(schemas: list[dict]) -> list[dict]:
    return [{"type": "function", "function": {"name": s["name"], "description": s["description"],
                                              "parameters": s["input_schema"]}}
            for s in schemas]


def messages(system: str, history: list) -> list[dict]:
    out = [{"role": "system", "content": system}]
    names = {}
    for m in history:
        content = m["content"]
        if isinstance(content, str):
            out.append({"role": m["role"], "content": content})
        elif m["role"] == "assistant":
            calls = []
            for b in content:
                if b.type == "tool_use":
                    names[b.id] = b.name
                    calls.append({"function": {"name": b.name, "arguments": b.input}})
            text = "\n".join(b.text for b in content if b.type == "text")
            out.append({"role": "assistant", "content": text, "tool_calls": calls})
        else:
            for r in content:
                out.append({"role": "tool", "tool_name": names.get(r["tool_use_id"], ""),
                            "content": r["content"]})
    return out


def reply(data: dict, ids) -> SimpleNamespace:
    msg = data["message"]
    blocks = []
    if text := (msg.get("content") or "").strip():
        blocks.append(SimpleNamespace(type="text", text=text))
    for call in msg.get("tool_calls") or []:
        fn = call["function"]
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"_raw": args}
        blocks.append(SimpleNamespace(type="tool_use", id=f"call_{next(ids)}", name=fn["name"],
                                      input=args))
    if data.get("done_reason") == "length":
        stop = "max_tokens"
    else:
        stop = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
    usage = SimpleNamespace(input_tokens=data.get("prompt_eval_count", 0),
                            output_tokens=data.get("eval_count", 0))
    return SimpleNamespace(content=blocks, stop_reason=stop, usage=usage, model=None)


class OllamaLLM:
    def __init__(self, model: str, ctx: int = 32768, think: bool = False, url: str = URL):
        self.model = f"ollama:{model}"
        self.name, self.ctx, self.think, self.url = model, ctx, think, url
        self.ids = count(1)

    def __call__(self, system: str, schemas: list[dict], history: list):
        body = {"model": self.name, "messages": messages(system, history), "tools": tools(schemas),
                "stream": False, "think": self.think,
                "options": {"num_ctx": self.ctx, "temperature": 0.2}}
        req = urllib.request.Request(self.url, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=1800) as r:
            return reply(json.loads(r.read()), self.ids)
