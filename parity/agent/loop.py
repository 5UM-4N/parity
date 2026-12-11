from dataclasses import dataclass

from .budget import PRICES, Budget, BudgetExceeded
from .guard import scan
from .tools import Toolbox
from .trace import Trace

MODEL = "claude-opus-5-5"
MAX_RESULT = 30_000

SYSTEM = """You port a backend service from one stack to another, one endpoint group at a time.

old/ holds the service being replaced. It is the specification: match its observable HTTP \
behaviour exactly - status codes, JSON shape, field order where it matters, error bodies, \
headers. new/ holds the port in progress. Keep its language, existing style and helpers; when \
search_docs is available, check unfamiliar syntax and APIs there instead of guessing.

Parity is measured by replaying real recorded traffic against both services. Work in this \
loop: read the old code for the group, write the new code, call run_parity, then read \
get_mismatches and fix what differs. Batch several edits before each run_parity; it is slow.

Rules:
- Implement behaviour. Never hard-code values seen in recorded traffic; such writes are \
rejected.
- Do not change endpoints outside the current group unless a shared helper needs it, and \
re-check their parity if you do.
- If a difference is caused by a bug in old that a client could never rely on (for example a \
stack trace leak), say so in your final message instead of copying it.
- Stop when the group reaches 100% or when the remaining differences cannot be fixed, and \
end with a short summary of what you changed and what is left."""


def task(group: str, endpoints: list[str]) -> str:
    eps = "\n".join(f"- {e}" for e in endpoints)
    return (f"Port the `{group}` group to new/:\n{eps}\n\n"
            "Start by listing old/ and new/ to find the relevant code.")


class ClaudeLLM:
    def __init__(self, model: str = MODEL, effort: str = "high"):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model
        self.effort = effort

    def __call__(self, system: str, tools: list[dict], messages: list):
        with self.client.beta.messages.stream(
            model=self.model,
            max_tokens=64000,
            system=system,
            tools=tools,
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            return stream.get_final_message()


@dataclass
class Outcome:
    group: str
    status: str
    parity: float | None
    usd: float
    steps: int
    runs: list[int]
    note: str = ""


def _clip(text: str) -> str:
    return text if len(text) <= MAX_RESULT else text[:MAX_RESULT] + "\n... truncated"


def _result(block, text: str, is_error: bool) -> dict:
    return {"type": "tool_result", "tool_use_id": block.id, "content": _clip(text),
            "is_error": is_error}


def run_group(llm, box: Toolbox, budget: Budget, trace: Trace, group: str,
              target: float = 1.0) -> Outcome:
    messages: list = [{"role": "user", "content": task(group, box.groups[group])}]
    trace.log("start", group=group)
    status, note = "stopped", ""
    while True:
        try:
            budget.check()
        except BudgetExceeded as e:
            status, note = "budget", str(e)
            break
        msg = llm(SYSTEM, box.schemas, messages)
        if getattr(msg, "model", None) in PRICES:
            budget.model = msg.model
        cost = budget.charge(msg.usage)
        trace.log("model", stop=msg.stop_reason, usd=round(cost, 4), total=round(budget.usd, 4),
                  text=[b.text for b in msg.content if b.type == "text"])
        messages.append({"role": "assistant", "content": msg.content})

        if msg.stop_reason == "refusal":
            status, note = "refused", "the model declined to continue"
            break
        if msg.stop_reason == "pause_turn":
            continue
        uses = [b for b in msg.content if b.type == "tool_use"]
        if msg.stop_reason == "max_tokens":
            messages.append({"role": "user", "content": [
                _result(b, "cut off: output limit reached; write smaller files", True)
                for b in uses] or "Your reply was cut off. Continue."})
            continue
        if not uses:
            status, note = "finished", "\n".join(b.text for b in msg.content if b.type == "text")
            break

        results = []
        for b in uses:
            out, err = box.call(b.name, b.input)
            trace.log("tool", name=b.name, path=b.input.get("path"), error=err,
                      result=out[:500])
            results.append(_result(b, out, err))
        messages.append({"role": "user", "content": results})

        last = box.history[-1] if box.history else None
        if last and last["group"] == group and (last["parity"] or 0) >= target:
            status = "done"
            break

    parity = next((h["parity"] for h in reversed(box.history) if h["group"] == group), None)
    out = Outcome(group, status, parity, round(budget.usd, 4), budget.steps,
                  [h["run"] for h in box.history if h["group"] == group], note)
    trace.log("end", **out.__dict__)
    return out


def audit(box: Toolbox) -> dict[str, list[str]]:
    found = {}
    for path in box.ws.list_files("new"):
        if hits := scan(box.ws.read(path), box.prints):
            found[path] = hits
    return found
