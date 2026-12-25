"""
Gap 7 - MULTI-AGENT: a ROUTER + two SPECIALISTS + HANDOFF to a human
=====================================================================
Pattern: "supervisor / handoff". A cheap ROUTER reads each message and hands it to the
right specialist. Each specialist has its OWN short prompt and ONLY the tools it needs:

    customer message
          │
      ROUTER (cheap model, structured output: which route?)
     ┌────┼──────────────┬──────────────┐
   SALES   SUPPORT        HUMAN          OUT_OF_SCOPE
   products, orders,      angry/complex   polite no
   prices    delivery,     → ticket for
             returns         a person

Why split at all?
  - Smaller prompts and fewer tools per agent = fewer tool mistakes ("tool misuse").
  - Least privilege: sales can't touch orders; support can't change prices.
  - Model routing: classifying is easy, so the router uses the cheap model.

THE WARNING (from the guide): more agents = more cost, more latency, more ways to fail.
Only keep this design if it beats ONE agent on your eval set (concepts/judge_demo.py).
For SunPoa's 8 documents, one agent is honestly enough - this shows the PATTERN.

Run:  python advanced/06_multi_agent.py
"""
import json
from typing import Literal

from pydantic import BaseModel

from common import client, MODEL, CHEAP_MODEL
from rag_demo import TOOL_FUNCTIONS, TOOLS

# ------------------------------------------------------------------ the ROUTER
ROUTES = ["sales", "support", "human", "out_of_scope"]
ROUTER_SCHEMA = {
    "type": "object",
    "properties": {
        "route": {"type": "string", "enum": ROUTES},
        "reason": {"type": "string"},
    },
    "required": ["route", "reason"],
    "additionalProperties": False,
}


class Route(BaseModel):
    route: Literal["sales", "support", "human", "out_of_scope"]
    reason: str


ROUTER_PROMPT = (
    "You route WhatsApp messages for SunPoa Solar, a solar shop. Pick ONE route:\n"
    "- sales: products, prices, stock, what to buy, payment options before buying\n"
    "- support: an existing order, delivery, returns, refunds, warranty, installation, product care\n"
    "- human: the customer is angry, threatens legal action, asks for a person, or it's a complaint\n"
    "- out_of_scope: anything not about the shop"
)


def route(message: str) -> Route:
    response = client.messages.create(
        model=CHEAP_MODEL, max_tokens=300, system=ROUTER_PROMPT,
        messages=[{"role": "user", "content": message}],
        output_config={"format": {"type": "json_schema", "schema": ROUTER_SCHEMA}},
    )
    text = "".join(b.text for b in response.content if b.type == "text")
    return Route.model_validate_json(text)


# ------------------------------------------------------------------ the SPECIALISTS
ORDERS = {"SP-2041": {"status": "OUT_FOR_DELIVERY", "eta": "today before 6pm", "courier": "G4S"}}


def check_order_status(order_id: str) -> str:
    order = ORDERS.get(order_id.strip().upper())
    return json.dumps(order if order else {"error": f"No order {order_id}. Ask the customer to check the number."})


ORDER_TOOL = {
    "name": "check_order_status", "strict": True,
    "description": "Get the delivery status of an existing order by its number, e.g. SP-2041.",
    "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                     "required": ["order_id"], "additionalProperties": False},
}
by_name = {t["name"]: t for t in TOOLS}

STYLE = ("Facts ONLY from tool results; never guess. WhatsApp style: warm, 2-3 short sentences, "
         "*single asterisks* for bold.")
SPECIALISTS = {
    # Least privilege: each specialist gets only the tools its job needs.
    "sales": {
        "prompt": "You are SunPoa Solar's SALES assistant: help customers choose and buy. " + STYLE,
        "tools": [by_name["lookup_product"], by_name["search_knowledge"]],
    },
    "support": {
        "prompt": "You are SunPoa Solar's SUPPORT assistant: orders, delivery, returns, warranty. " + STYLE,
        "tools": [ORDER_TOOL, by_name["search_knowledge"]],
    },
}
FUNCTIONS = {**TOOL_FUNCTIONS, "check_order_status": check_order_status}


def run_specialist(name: str, message: str, max_turns: int = 5) -> str:
    """Same manual loop as always - just a different prompt and tool list per specialist."""
    spec = SPECIALISTS[name]
    messages = [{"role": "user", "content": message}]
    for _ in range(max_turns):
        r = client.messages.create(model=MODEL, max_tokens=1024, system=spec["prompt"],
                                   tools=spec["tools"], messages=messages)
        messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason != "tool_use":
            return "".join(b.text for b in r.content if b.type == "text")
        results = []
        for b in r.content:
            if b.type == "tool_use":
                print(f"      [{name} → {b.name}] {b.input}")
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": FUNCTIONS[b.name](**b.input)})
        messages.append({"role": "user", "content": results})
    return "Let me pass this to a colleague."


def handle(message: str) -> str:
    """The whole system: route, then hand off."""
    r = route(message)
    print(f"   🧭 router → {r.route.upper()}  ({r.reason})")
    if r.route in SPECIALISTS:
        return run_specialist(r.route, message)
    if r.route == "human":
        # HANDOFF to a person: in production, create a ticket / notify the team's WhatsApp.
        return "I'm sorry about this. I've passed your message to our team, and a person will reply shortly. 🙏"
    return "I can only help with SunPoa Solar products, orders and policies. What can I help you with?"


if __name__ == "__main__":
    for msg in [
        "Which battery should I get for a small shop, and how much is it?",
        "Where is my order SP-2041?",
        "This is the third time my lamp broke!! I want to speak to a manager NOW.",
        "Who won the Premier League last season?",
    ]:
        print(f"\n👤 {msg}")
        print(f"🤖 {handle(msg)}")
