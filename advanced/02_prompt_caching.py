"""
Gap 3 - PROMPT CACHING
======================
The API is stateless, so every turn RE-SENDS the same system prompt, tools and history.
Without caching you pay full price to re-read them every single time.

Prompt caching lets the API remember a PREFIX of the request for ~5 minutes:
  - 1st request : the prefix is WRITTEN to the cache   (costs 1.25x normal input)
  - later turns : the prefix is READ from the cache    (Sonnet 5.5: $0.10/M instead of $2/M = 95% off)
                  and the model starts answering faster.

THE ONE RULE: caching is a PREFIX MATCH. The request is read in this order:
      tools  ->  system  ->  messages
  Any byte that changes early in that order (a timestamp in the system prompt, a reordered
  tool list) invalidates everything after it. Keep the stable stuff first and never edit it.

THE ONE LINE: `cache_control={"type": "ephemeral"}` on the request = automatic caching
  (the API caches up to the last cacheable block for you).

The prefix must be at least ~512 tokens on Sonnet 5.5 or nothing is cached (no error,
just zero cache tokens). Here the shop's whole knowledge base sits in the system prompt,
which is big enough.

Run:  python advanced/02_prompt_caching.py
"""
import json

from common import client, MODEL, PRICES, cost_of
from shop_data import KNOWLEDGE, PRODUCTS

# A big, STABLE system prompt: the same bytes on every request. No dates, no ids.
SYSTEM = (
    "You are SunPoa Solar's WhatsApp assistant. Answer ONLY from the shop data below, "
    "warmly and in 1-3 short sentences.\n\nSHOP DATA:\n"
    + json.dumps({"products": PRODUCTS, "knowledge": KNOWLEDGE}, indent=1, sort_keys=True)
    # sort_keys=True: the JSON comes out byte-identical every run, so the cache keeps matching
)

QUESTIONS = [
    "How much is the 200W panel?",
    "And how long is its warranty?",
    "Can I pay with M-PESA?",
]


def chat(use_cache: bool) -> float:
    """Run the 3-question conversation. Returns the total cost in dollars."""
    messages, total = [], 0.0
    for q in QUESTIONS:
        messages.append({"role": "user", "content": q})
        extra = {"cache_control": {"type": "ephemeral"}} if use_cache else {}   # <- THE line
        response = client.messages.create(model=MODEL, max_tokens=300, system=SYSTEM,
                                          messages=messages, **extra)
        messages.append({"role": "assistant", "content": response.content})

        u = response.usage
        cost = cost_of(MODEL, u)
        total += cost
        print(f"  Q: {q}")
        print(f"     input={u.input_tokens:<5} cache_write={u.cache_creation_input_tokens or 0:<5} "
              f"cache_read={u.cache_read_input_tokens or 0:<5} output={u.output_tokens:<4} -> ${cost:.5f}")
    return total


if __name__ == "__main__":
    print("WITHOUT caching (every turn pays full price for the whole prompt):")
    no_cache = chat(use_cache=False)

    print("\nWITH caching (turn 1 writes the cache, turns 2-3 read it cheaply):")
    with_cache = chat(use_cache=True)

    print(f"\nTotal without cache: ${no_cache:.5f}")
    print(f"Total with cache:    ${with_cache:.5f}")
    if with_cache < no_cache:
        print(f"Saved {(1 - with_cache / no_cache):.0%} on just 3 turns. Longer chats save more.")
    print("\nTip: if cache_read stays 0, something in the prefix is changing between requests,")
    print("     or the prefix is below the minimum size. Check it with response.usage, like above.")
