"""
Shared helpers for the advanced/ examples.

- Reuses the SunPoa Solar shop bot from concepts/ (tools, data, system prompt).
- Holds the model names and PRICES in one place.
- CostTracker: turns `response.usage` into money (used by 01, 02, 07).

Not run directly - the numbered files import it.
"""
import sys
from pathlib import Path

# Let these examples import the shop bot from ../concepts/ (rag_demo.py, shop_data.py)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "concepts"))

from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"        # the main model (same as the rest of the project)
CHEAP_MODEL = "claude-haiku-5-5"   # for simple jobs: routing, summarising (much cheaper)

# USD per 1 MILLION tokens. Check the Anthropic pricing page before relying on these.
# cache_write = 1.25x input (5-minute cache); cache_read = the discounted price for cache hits.
PRICES = {
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5":  {"input": 0.10, "output": 0.50,  "cache_read": 0.01, "cache_write": 0.125},
}


def cost_of(model: str, usage) -> float:
    """Dollar cost of ONE API response, from its `usage` block.

    usage has 4 token counts, each billed at a different price:
      input_tokens                 - normal (uncached) input
      cache_creation_input_tokens  - input written INTO the cache (slightly dearer)
      cache_read_input_tokens      - input read FROM the cache (very cheap)
      output_tokens                - what the model wrote (the most expensive)
    """
    p = PRICES[model]
    return (
        (usage.input_tokens or 0) * p["input"]
        + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * p["cache_write"]
        + (getattr(usage, "cache_read_input_tokens", 0) or 0) * p["cache_read"]
        + (usage.output_tokens or 0) * p["output"]
    ) / 1_000_000


class BudgetExceeded(Exception):
    """Raised when a task has spent its budget. A STOP CONDITION, like max_turns."""


class CostTracker:
    """Adds up the cost of every call in a task, and enforces a budget."""

    def __init__(self, budget_usd: float | None = None):
        self.budget_usd = budget_usd
        self.total_usd = 0.0
        self.calls = 0

    def add(self, model: str, usage) -> float:
        cost = cost_of(model, usage)
        self.total_usd += cost
        self.calls += 1
        # Check AFTER each call: the call that crosses the line is the last one allowed.
        if self.budget_usd is not None and self.total_usd > self.budget_usd:
            raise BudgetExceeded(
                f"spent ${self.total_usd:.4f} of a ${self.budget_usd:.4f} budget after {self.calls} calls"
            )
        return cost

    def summary(self) -> str:
        return f"{self.calls} calls, ${self.total_usd:.4f}"
