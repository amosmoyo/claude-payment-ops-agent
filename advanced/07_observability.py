"""
Gap 8 - OBSERVABILITY: traces + a metrics report
================================================
Evals test BEFORE release. Observability watches what happens AFTER, with real users.
"If you can't see it, you can't fix it."

A TRACE = the full story of one task, made of SPANS (timed steps):

    trace: "How much is the 200W panel?"            2.8s   $0.0061   ok
      ├─ span: model_call #1   1.3s  in=1180 out=60  stop=tool_use
      ├─ span: tool lookup_product  0.001s  ok
      └─ span: model_call #2   1.5s  in=1290 out=45  stop=end_turn

Every span records: what ran, how long, tokens, cost, result/error. Saved as JSON lines,
one trace per line, to advanced/logs/traces.jsonl (git-ignored, like the audit log).

Then the METRICS from the guide's table, computed from the traces:
    task success rate, steps per task, tool error rate, cost per task, latency p50/p95

This is the same idea as Langfuse / LangSmith / OpenTelemetry - they add dashboards and
search, but the data they collect looks like this. Unlike my step 3 AUDIT log (who did
what, tamper-proof, for compliance), traces are for ENGINEERS (speed, cost, errors).

Run:  python advanced/07_observability.py
"""
import json
import statistics
import time
import uuid
from pathlib import Path

from common import client, MODEL, cost_of
from rag_demo import SYSTEM_PROMPT, TOOL_FUNCTIONS, TOOLS

TRACE_FILE = Path(__file__).parent / "logs" / "traces.jsonl"


class Trace:
    """Collects the spans of ONE task, then writes them as one JSON line."""

    def __init__(self, task: str):
        self.data = {"trace_id": uuid.uuid4().hex[:8], "task": task, "spans": [],
                     "start": time.time(), "status": "ok"}

    def span(self, kind: str, started: float, **attrs) -> None:
        self.data["spans"].append({"kind": kind, "ms": round((time.time() - started) * 1000), **attrs})

    def finish(self, status: str = "ok", **attrs) -> dict:
        d = self.data
        d.update(status=status, ms=round((time.time() - d["start"]) * 1000), **attrs)
        d["cost_usd"] = round(sum(s.get("cost_usd", 0) for s in d["spans"]), 6)
        d["steps"] = sum(1 for s in d["spans"] if s["kind"] == "model_call")
        TRACE_FILE.parent.mkdir(exist_ok=True)
        with TRACE_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(d) + "\n")
        return d


def traced_agent(question: str, max_turns: int = 6) -> dict:
    """The usual loop, with a span around every model call and every tool call."""
    trace = Trace(question)
    messages = [{"role": "user", "content": question}]
    try:
        for _ in range(max_turns):
            t0 = time.time()
            r = client.messages.create(model=MODEL, max_tokens=1024, system=SYSTEM_PROMPT,
                                       tools=TOOLS, messages=messages)
            trace.span("model_call", t0, model=MODEL, stop=r.stop_reason,
                       tokens_in=r.usage.input_tokens, tokens_out=r.usage.output_tokens,
                       cost_usd=round(cost_of(MODEL, r.usage), 6),
                       request_id=getattr(r, "_request_id", None))   # quote this to Anthropic support
            messages.append({"role": "assistant", "content": r.content})

            if r.stop_reason != "tool_use":
                reply = "".join(b.text for b in r.content if b.type == "text")
                return trace.finish("ok", reply=reply)

            results = []
            for b in r.content:
                if b.type != "tool_use":
                    continue
                t0 = time.time()
                try:
                    out = TOOL_FUNCTIONS[b.name](**b.input)
                    trace.span("tool", t0, tool=b.name, args=b.input, ok=True)
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
                except Exception as exc:
                    trace.span("tool", t0, tool=b.name, args=b.input, ok=False, error=str(exc))
                    results.append({"type": "tool_result", "tool_use_id": b.id,
                                    "content": f"Error: {exc}", "is_error": True})
            messages.append({"role": "user", "content": results})
        return trace.finish("max_turns")
    except Exception as exc:                       # API errors etc. are recorded, not lost
        return trace.finish("error", error=str(exc))


def percentile(values: list[float], p: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


def report(traces: list[dict]) -> None:
    """The guide's metrics table, computed from the traces."""
    ms = [t["ms"] for t in traces]
    tools = [s for t in traces for s in t["spans"] if s["kind"] == "tool"]
    print("\n📊 METRICS")
    print(f"   task success rate : {sum(t['status'] == 'ok' for t in traces)}/{len(traces)}")
    print(f"   steps per task    : {statistics.mean(t['steps'] for t in traces):.1f} model calls on average")
    print(f"   tool calls        : {len(tools)}  (errors: {sum(not s['ok'] for s in tools)})")
    print(f"   cost per task     : ${statistics.mean(t['cost_usd'] for t in traces):.4f} average, "
          f"${sum(t['cost_usd'] for t in traces):.4f} total")
    print(f"   latency           : p50 {percentile(ms, 50) / 1000:.1f}s, p95 {percentile(ms, 95) / 1000:.1f}s")
    slowest = max(traces, key=lambda t: t["ms"])
    print(f"   slowest task      : {slowest['ms'] / 1000:.1f}s  '{slowest['task']}'  (trace {slowest['trace_id']})")
    print(f"\n   Full traces: {TRACE_FILE}")


if __name__ == "__main__":
    questions = [
        "How much is the 200W panel?",
        "What's your returns policy?",
        "Do you deliver to Eldoret, and how much?",
        "Are you open on Sundays?",
        "How much is the starter kit and can I pay daily?",
    ]
    traces = []
    for q in questions:
        t = traced_agent(q)
        traces.append(t)
        tools = [s["tool"] for s in t["spans"] if s["kind"] == "tool"]
        print(f"🔎 [{t['trace_id']}] {t['ms'] / 1000:.1f}s ${t['cost_usd']:.4f} {t['steps']} steps "
              f"tools={tools}  {q}")
    report(traces)
