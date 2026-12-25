"""
Gap 4 - MEMORY SUMMARIES (keeping long chats small)
===================================================
Every turn re-sends the WHOLE history. A WhatsApp customer who chats for weeks would
eventually send thousands of tokens per message: slow, expensive, and the model starts
to lose track ("context overflow": the agent forgets early steps).

THE FIX: when the history gets long, replace the OLD part with a short SUMMARY and keep
only the most recent messages word for word.

    before:  [m1 m2 m3 m4 m5 m6 m7 m8 m9 m10 m11 m12]  + new question
    after:   [summary of m1..m8] [m9 m10 m11 m12]       + new question

Design choices shown here:
  - The summary is written by the CHEAP model (Haiku): summarising is an easy job.
    That's "model routing" in miniature: the right model for each step.
  - The summary keeps FACTS (names, order numbers, decisions), not chit-chat.
    "Store only verified facts. A wrong memory misleads every future run."
  - Cut only at a clean boundary: a plain user text message. Never split a tool_use
    from its tool_result, or the API rejects the history.
  - The summary goes INTO the messages (as the first turn), not into the system prompt,
    so the system prompt stays byte-identical (good for prompt caching, see 02).

Run:  python advanced/03_memory_summary.py
"""
from common import client, MODEL, CHEAP_MODEL

MAX_MESSAGES = 8      # when history is longer than this, summarise
KEEP_RECENT = 4       # always keep this many recent messages word for word

SYSTEM = "You are SunPoa Solar's friendly WhatsApp assistant. Be brief."

# A long, made-up earlier conversation (12 messages) - the facts we must not lose are inside.
HISTORY = [
    {"role": "user", "content": "Hi, I'm Wanjiru from Nakuru."},
    {"role": "assistant", "content": "Hi Wanjiru! How can I help today?"},
    {"role": "user", "content": "I'm looking at lighting for my shop."},
    {"role": "assistant", "content": "Great. The Home Starter Kit comes with 4 bulbs and a 100W panel."},
    {"role": "user", "content": "I ordered the starter kit last week, order SP-2041."},
    {"role": "assistant", "content": "Thanks! I've noted order SP-2041."},
    {"role": "user", "content": "I'm paying with Lipa Mdogo Mdogo, KES 100 a day."},
    {"role": "assistant", "content": "Perfect, that plan works for the starter kit."},
    {"role": "user", "content": "Nice weather today!"},
    {"role": "assistant", "content": "It is! Anything else I can help with?"},
    {"role": "user", "content": "I might add a study lamp for my daughter later."},
    {"role": "assistant", "content": "The Solar Study Lamp is KES 1,200 whenever you're ready."},
]


def is_clean_cut(msg: dict) -> bool:
    """A safe place to cut: a user message that is plain text (not a list of tool_results)."""
    return msg["role"] == "user" and isinstance(msg["content"], str)


def compact(history: list) -> list:
    """If history is too long, summarise the old part. Returns the new (shorter) history."""
    if len(history) <= MAX_MESSAGES:
        return history

    # Find the cut point: keep at least KEEP_RECENT messages, starting at a clean user turn.
    cut = len(history) - KEEP_RECENT
    while cut > 0 and not is_clean_cut(history[cut]):
        cut -= 1
    old, recent = history[:cut], history[cut:]

    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in old)
    response = client.messages.create(
        model=CHEAP_MODEL,                      # cheap model for an easy job
        max_tokens=300,
        system="You summarise customer chats for a shop assistant. Keep every FACT (name, town, "
               "order numbers, products, payment plans, promises made). Drop small talk. "
               "Bullet points, under 80 words.",
        messages=[{"role": "user", "content": transcript}],
    )
    summary = "".join(b.text for b in response.content if b.type == "text")
    print(f"  🗜️  compacted {len(old)} old messages into this summary:\n{summary}\n")

    # Put the summary in as a normal first turn, then the recent messages.
    # (The user/assistant pair keeps the roles alternating, which the API requires.)
    return [
        {"role": "user", "content": f"[Summary of our earlier conversation]\n{summary}"},
        {"role": "assistant", "content": "Thanks, I have the context."},
    ] + recent


if __name__ == "__main__":
    print(f"History before: {len(HISTORY)} messages")
    history = compact(HISTORY)
    print(f"History after:  {len(history)} messages\n")

    # The test: can the bot still answer from facts that were in the SUMMARISED part?
    question = "Remind me, what's my name, my town, and my order number?"
    history.append({"role": "user", "content": question})
    # max_tokens must leave room for the model's (hidden) thinking AND its answer.
    response = client.messages.create(model=MODEL, max_tokens=1024, system=SYSTEM, messages=history)
    reply = "".join(b.text for b in response.content if b.type == "text")
    print(f"👤 {question}\n🤖 {reply}")
    if not reply.strip():
        # Never trust an empty answer silently: report WHY it stopped (lesson from weeki.py).
        print(f"   (empty reply: stop_reason={response.stop_reason}, blocks={[b.type for b in response.content]})")

    ok = all(fact in reply for fact in ["Wanjiru", "Nakuru", "SP-2041"])
    print(f"\n{'✅' if ok else '❌'} facts survived the summary: Wanjiru, Nakuru, SP-2041")
