"""
Gap 1 + 2 - BUDGET STOP and REPEATED-FAILURE STOP
=================================================
Two stop conditions my loops were missing (from the guide's "stop when" list):

  Stop when = goal met | step cap | BUDGET | REPEATED FAILURE | human needed
                ✅          ✅        (here)     (here)            ✅ step 2

1. BUDGET: every response has `usage` (token counts). Convert it to money after
   every call; when a task passes its budget, stop. Protects against the
   "silent cost explosion" failure mode (bill rises, nothing visible happens).

2. REPEATED FAILURE: if the SAME tool with the SAME arguments fails twice, retrying
   a third time won't help. Stop and escalate to a human instead of looping.
   Protects against the "infinite loop" failure mode.

Both are enforced in CODE, not by asking the model nicely.
"Graceful failure": when we stop, we say what happened instead of guessing.

Run:  python advanced/01_budget_and_failures.py
"""
import json

from common import client, MODEL, CostTracker, BudgetExceeded
from rag_demo import TOOLS, TOOL_FUNCTIONS, SYSTEM_PROMPT


# --- A tool that is "down": the order system times out every time ---------------
def check_order_status(order_id: str) -> str:
    # The message invites a retry, which is what tempts a model into a loop.
    raise TimeoutError("Order system timed out. This is temporary, please retry.")


ORDER_TOOL = {
    "name": "check_order_status", "strict": True,
    "description": "Get the delivery status of a customer's order by order number, e.g. SP-2041.",
    "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                     "required": ["order_id"], "additionalProperties": False},
}
ALL_TOOLS = TOOLS + [ORDER_TOOL]
ALL_FUNCTIONS = {**TOOL_FUNCTIONS, "check_order_status": check_order_status}


class RepeatedFailure(Exception):
    """Raised when the same tool call has failed too many times. Another STOP CONDITION."""


class FailureTracker:
    """Counts failures per (tool name, exact arguments)."""

    def __init__(self, max_same_failures: int = 2):
        self.max = max_same_failures
        self.counts: dict[str, int] = {}

    def record(self, name: str, args: dict) -> None:
        # sort_keys so {"a":1,"b":2} and {"b":2,"a":1} count as the same call
        key = f"{name}:{json.dumps(args, sort_keys=True)}"
        self.counts[key] = self.counts.get(key, 0) + 1
        if self.counts[key] >= self.max:
            raise RepeatedFailure(f"{name}({args}) failed {self.counts[key]} times")


def run(question: str, budget_usd: float, max_turns: int = 8) -> str:
    """The usual manual loop, plus the two new stop conditions."""
    cost = CostTracker(budget_usd)
    failures = FailureTracker(max_same_failures=2)
    messages = [{"role": "user", "content": question}]

    try:
        for _ in range(max_turns):                                        # stop condition: step cap
            response = client.messages.create(model=MODEL, max_tokens=1024, system=SYSTEM_PROMPT,
                                              tools=ALL_TOOLS, messages=messages)
            spent = cost.add(MODEL, response.usage)                        # stop condition: budget
            print(f"    💰 call {cost.calls}: ${spent:.4f} (total ${cost.total_usd:.4f})")
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "tool_use":
                results = []
                for block in response.content:
                    if block.type != "tool_use":
                        continue
                    try:
                        out = ALL_FUNCTIONS[block.name](**block.input)
                        results.append({"type": "tool_result", "tool_use_id": block.id, "content": out})
                    except Exception as exc:
                        print(f"    ⚠️  {block.name}({block.input}) failed: {exc}")
                        failures.record(block.name, block.input)          # stop condition: repeated failure
                        results.append({"type": "tool_result", "tool_use_id": block.id,
                                        "content": f"Error: {exc}", "is_error": True})
                messages.append({"role": "user", "content": results})
                continue

            return "".join(b.text for b in response.content if b.type == "text")
        return "Sorry, this is taking too long. A team member will follow up."

    # --- Graceful failure: say what happened, hand over, never guess ---
    except BudgetExceeded as e:
        print(f"    ⛔ BUDGET STOP: {e}")
        return "Sorry, I couldn't finish this one. I've passed it to a team member who'll reply shortly."
    except RepeatedFailure as e:
        print(f"    ⛔ REPEATED-FAILURE STOP: {e} -> escalating to a human")
        return ("Sorry, our order system isn't responding right now. I've raised it with our team, "
                "and someone will update you on your order shortly. You can also call 0700 000 000.")
    finally:
        print(f"    🧾 task cost: {cost.summary()}")


def selftest() -> None:
    """Prove the trackers work WITHOUT spending money (no API calls)."""
    f = FailureTracker(2)
    f.record("check_order_status", {"order_id": "SP-1"})       # 1st failure: fine
    f.record("check_order_status", {"order_id": "SP-2"})       # different args: counted separately
    try:
        f.record("check_order_status", {"order_id": "SP-1"})   # 2nd identical failure: must stop
        raise AssertionError("should have stopped")
    except RepeatedFailure:
        pass

    class FakeUsage:                                           # pretend a call used 100k output tokens
        input_tokens, output_tokens = 1000, 100_000
        cache_creation_input_tokens = cache_read_input_tokens = 0
    c = CostTracker(budget_usd=0.50)
    try:
        c.add(MODEL, FakeUsage())                              # 100k x $10/M = $1.00 > $0.50
        raise AssertionError("should have stopped")
    except BudgetExceeded:
        pass
    print("selftest: ✅ repeated-failure stop works, ✅ budget stop works\n")


if __name__ == "__main__":
    selftest()

    print("1) Normal question, comfortable budget ($0.05):")
    print("   🤖", run("How much is the 100W panel?", budget_usd=0.05))

    print("\n2) Same question, tiny budget ($0.002) - should stop gracefully:")
    print("   🤖", run("How much is the 100W panel?", budget_usd=0.002))

    print("\n3) Order system is down - should stop after the same call fails twice:")
    print("   🤖", run("Where is my order SP-2041?", budget_usd=0.10))
