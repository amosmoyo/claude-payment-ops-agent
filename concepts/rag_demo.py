"""
Concept demo 1 - RAG (Retrieval-Augmented Generation)
=====================================================
A WhatsApp-style shop assistant for "SunPoa Solar" (fake data in shop_data.py).

THE PROBLEM RAG SOLVES
  Claude knows a lot about the world, but NOTHING about your business: your prices,
  your returns policy, your opening hours. If you just ask it, it will guess (and a
  guessed refund policy is a real problem with real customers). You also can't paste
  your whole knowledge base into every request: it may be thousands of pages.

THE RAG IDEA, in 3 steps
  1. RETRIEVE : search the knowledge base for the few passages that match the question
  2. AUGMENT  : put ONLY those passages into the context (as a tool result)
  3. GENERATE : Claude answers using those passages, and nothing else

HOW IT'S BUILT HERE (you already know every piece)
  - search_knowledge(query) is just a TOOL, like check_switch_status.
    Claude decides WHEN to search and WHAT to search for. Letting the agent choose
    its own search words is called "agentic RAG", and it works better than searching
    with the customer's raw words (e.g. "Mombasa" -> Claude searches "delivery outside Nairobi").
  - lookup_product(query) is a normal tool for STRUCTURED data (exact prices/stock).
    Rule of thumb: exact facts -> a lookup tool; free-text documents -> RAG search.
  - The loop is the same manual loop as tooluse_SIT.py.

THE SEARCH ITSELF
  We use simple keyword scoring (no extra libraries) so you can see exactly how it works.
  Real systems often use "vector search": an embeddings model turns text into numbers
  so that "refund" can match "money back" even with no shared words. The agent code
  stays the same - only search() changes.

Run:
  python concepts/rag_demo.py           # chat with the shop assistant (has memory)
  python concepts/rag_demo.py --demo    # run 4 sample questions and show the sources
"""
import json
import math
import re
import sys

from dotenv import load_dotenv
import anthropic

from shop_data import KNOWLEDGE, PRODUCTS   # the fake business data (same folder)

sys.stdout.reconfigure(encoding="utf-8")    # Windows: allow emojis and KES symbols to print
load_dotenv()                               # load ANTHROPIC_API_KEY from .env

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"


# =====================================================================
# --- 1. RETRIEVAL: a tiny keyword search engine ---
# =====================================================================

# Common words that carry no meaning for search ("the", "is"...). Ignoring them
# stops "what is the ..." from matching every passage.
STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "you", "your", "i", "my", "me", "we", "our",
    "to", "of", "in", "on", "for", "and", "or", "it", "can", "how", "what", "when", "much",
    "with", "be", "if", "any", "there", "this", "that", "have", "has", "get", "will", "please",
}


def tokenize(text: str) -> list[str]:
    """Split text into lowercase words, drop stopwords, and cut a plural 's' ("panels" -> "panel")."""
    words = re.findall(r"[a-z0-9]+", text.lower())          # letters/digits only
    out = []
    for w in words:
        if w in STOPWORDS:
            continue
        if len(w) > 3 and w.endswith("s"):                  # very simple "stemming"
            w = w[:-1]
        out.append(w)
    return out


# PRE-COMPUTE once at start-up (like building a search index):
# the words in every chunk, and how RARE each word is across all chunks.
CHUNK_WORDS = [set(tokenize(c["title"] + " " + c["text"])) for c in KNOWLEDGE]

# IDF ("inverse document frequency"): a word found in only 1 chunk ("refund") is a
# strong clue; a word found in every chunk is a weak one. Rare words score higher.
_ALL_WORDS = set().union(*CHUNK_WORDS)
IDF = {
    w: math.log(len(KNOWLEDGE) / sum(1 for words in CHUNK_WORDS if w in words)) + 1
    for w in _ALL_WORDS
}


def search(query: str, top_k: int = 3) -> list[dict]:
    """Return the top_k chunks that share the most (rare) words with the query."""
    q_words = set(tokenize(query))
    scored = []
    for chunk, words in zip(KNOWLEDGE, CHUNK_WORDS):
        # score = sum of the rarity of every query word this chunk contains
        score = sum(IDF[w] for w in q_words if w in words)
        if score > 0:                                        # skip chunks with no overlap at all
            scored.append((score, chunk))
    scored.sort(key=lambda pair: pair[0], reverse=True)     # best match first
    return [chunk for _, chunk in scored[:top_k]]


# =====================================================================
# --- 2. TOOLS: what Claude can call ---
# =====================================================================
def search_knowledge(query: str) -> str:
    """RAG tool: return matching knowledge-base passages, each with its id for traceability."""
    hits = search(query)
    if not hits:
        # An honest "nothing found" lets Claude say "I'm not sure" instead of guessing.
        return json.dumps({"results": [], "note": "No matching passages. Do not guess."})
    return json.dumps({"results": [{"id": c["id"], "title": c["title"], "text": c["text"]} for c in hits]})


def lookup_product(query: str) -> str:
    """Structured tool: exact product rows (price, stock) whose name or code matches the query."""
    q_words = set(tokenize(query))
    scored = []
    for code, p in PRODUCTS.items():
        name_words = set(tokenize(p["name"])) | {code.lower()}
        overlap = len(q_words & name_words)                  # how many words match
        if overlap:
            scored.append((overlap, {"code": code, **p}))
    # Keep only the BEST matches. "200W solar panel" shares 3 words with the 200W panel
    # but only 1-2 with the others, so we return just the 200W panel (less noise in context).
    best = max((s for s, _ in scored), default=0)
    matches = [row for s, row in scored if s == best]
    if not matches:
        return json.dumps({"results": [], "note": "No such product. Offer the catalogue instead.",
                           "catalogue": [p["name"] for p in PRODUCTS.values()]})
    return json.dumps({"results": matches})


TOOL_FUNCTIONS = {"search_knowledge": search_knowledge, "lookup_product": lookup_product}

QUERY_SCHEMA = {
    "type": "object",
    "properties": {"query": {"type": "string", "description": "Short search words, e.g. 'returns refund policy'"}},
    "required": ["query"],
    "additionalProperties": False,
}
TOOLS = [
    {"name": "search_knowledge", "strict": True, "input_schema": QUERY_SCHEMA,
     "description": "Search SunPoa Solar's policies and FAQs: delivery, returns, warranty, payment, "
                    "installation, opening hours, product care. Use for any question about how the shop works."},
    {"name": "lookup_product", "strict": True, "input_schema": QUERY_SCHEMA,
     "description": "Look up products by name or code to get the EXACT current price (KES) and stock. "
                    "Use for any question about what we sell, prices or availability."},
]


# =====================================================================
# --- 3. CONTEXT ENGINEERING: the system prompt ---
# This is where RAG becomes SAFE: the model is told to answer only from what
# the tools returned. Without this rule, RAG still lets it "fill gaps" by guessing.
# =====================================================================
SYSTEM_PROMPT = (
    "You are the WhatsApp assistant for SunPoa Solar, a solar shop in Nairobi. "
    "SCOPE: only help with SunPoa products, orders and shop policies; politely decline anything else. "
    # Added after judge_demo.py caught the bot saying "we sell inverters" (we don't) while
    # declining an off-topic question - it listed products from memory, without a tool call.
    "When declining, never list products from memory: just say 'our solar products' or look them up first. "
    "GROUNDING: every fact about prices, stock, delivery, returns, warranty, payment or hours MUST come "
    "from a tool result in this conversation. Search before answering. If the tools don't have the "
    "answer, say you're not sure and give the human contact number from the knowledge base. Never guess. "
    "STYLE: this is WhatsApp. Be warm and brief (2-4 short sentences), use plain words, "
    "write prices like 'KES 8,500', and end with a helpful next step when it fits. "
    "WhatsApp formatting only: *single asterisks* for bold, no ** and no # headings."
)


# =====================================================================
# --- 4. THE AGENT: same manual loop as tooluse_SIT.py ---
# Returns the reply AND the ids of every source used, so we can show (and later
# grade) exactly what the answer was based on. That's traceability.
# =====================================================================
def answer(question: str, history: list | None = None, verbose: bool = True, max_turns: int = 6):
    """Answer one customer message. Returns (reply_text, sources, updated_history)."""
    messages = list(history or []) + [{"role": "user", "content": question}]
    sources: list[str] = []                                   # chunk ids / product codes used

    for _ in range(max_turns):
        response = client.messages.create(
            model=MODEL, max_tokens=1024, system=SYSTEM_PROMPT, tools=TOOLS, messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "tool_use":
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                output = TOOL_FUNCTIONS[block.name](**block.input)
                found = json.loads(output)["results"]
                # remember WHAT was retrieved, for display and grading
                ids = [r.get("id") or r.get("code") for r in found]
                sources.extend(ids)
                if verbose:
                    print(f"  [{block.name}] '{block.input['query']}' -> {ids or 'nothing found'}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
            messages.append({"role": "user", "content": results})
            continue

        if response.stop_reason != "end_turn":
            raise RuntimeError(f"Unexpected stop_reason: {response.stop_reason}")

        reply = "".join(b.text for b in response.content if b.type == "text")
        return reply, list(dict.fromkeys(sources)), messages   # dict.fromkeys = de-duplicate, keep order

    raise RuntimeError("Too many tool turns.")


# =====================================================================
# --- 5. CLI ---
# =====================================================================
DEMO_QUESTIONS = [
    "Hi, how much is the 200W panel and do you have it?",
    "I'm in Mombasa, how long will delivery take and what does it cost?",
    "If I don't like the battery can I get my money back?",
    "Do you sell generators?",                      # not in the data: should NOT invent one
]

if __name__ == "__main__":
    if "--demo" in sys.argv:
        for q in DEMO_QUESTIONS:
            print(f"\n👤 Customer: {q}")
            reply, sources, _ = answer(q)
            print(f"🤖 SunPoa:   {reply}")
            print(f"   📚 based on: {sources or 'no sources'}")
        sys.exit(0)

    print("☀️  SunPoa Solar assistant (RAG demo). Ask about products, delivery, returns... 'exit' to quit.")
    history: list = []                              # memory for THIS chat (like week1test.py)
    while True:
        try:
            q = input("\n👤 You: ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        if not q:
            continue
        if q.lower() in {"exit", "quit"}:
            break
        try:
            reply, sources, history = answer(q, history)
        except (RuntimeError, anthropic.APIError) as e:
            print(f"  😕 Sorry, something went wrong: {e}")
            continue
        print(f"🤖 SunPoa: {reply}")
        print(f"   📚 based on: {sources or 'no sources'}")
