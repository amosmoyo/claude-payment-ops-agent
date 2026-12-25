"""
Gap 6 - EMBEDDINGS / VECTOR SEARCH (RAG that understands meaning)
=================================================================
My RAG demo uses KEYWORD search: "refund" only finds passages containing "refund".
Customers don't talk like your documents: they say "money back", "when do you close",
"my power keeps dying". Keyword search finds nothing, and the bot says "not sure".

EMBEDDINGS fix this. An embeddings model turns text into a list of numbers (a vector)
that captures MEANING. Similar meaning -> vectors that point the same way:

    "money back"        -> [0.12, -0.80, 0.33, ...]  ┐ point the same way
    "full refund ..."   -> [0.10, -0.78, 0.35, ...]  ┘ (high cosine similarity)

VECTOR SEARCH, in 3 steps:
  1. Embed every chunk ONCE, at start-up (real systems store these in a vector database).
  2. Embed the question.
  3. Return the chunks whose vectors are most similar (cosine similarity, -1..1).

This uses `fastembed`: a small, free embeddings model (BAAI/bge-small-en-v1.5, ~70 MB)
that runs on my laptop, no API key. The first run downloads the model.
In production you'd often use a hosted model instead (Anthropic recommends Voyage AI);
only the embed() function changes. The agent and its search tool stay the same.

Run:  python advanced/05_embeddings.py
"""
import numpy as np
from fastembed import TextEmbedding

from common import client  # noqa: F401  (loads .env / UTF-8 output; no Claude call needed here)
from rag_demo import search as keyword_search
from shop_data import KNOWLEDGE

model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

# Step 1: embed every chunk ONCE ("indexing"). Title + text gives the most context.
CHUNK_TEXTS = [f"{c['title']}. {c['text']}" for c in KNOWLEDGE]
CHUNK_VECTORS = np.array(list(model.passage_embed(CHUNK_TEXTS)))      # shape: (8 chunks, 384 numbers)
# Normalise each vector to length 1, so a dot product = cosine similarity.
CHUNK_VECTORS /= np.linalg.norm(CHUNK_VECTORS, axis=1, keepdims=True)


def vector_search(query: str, top_k: int = 2, min_score: float = 0.5) -> list[tuple[float, dict]]:
    """Return (score, chunk) pairs most similar in MEANING to the query."""
    q = np.array(list(model.query_embed([query]))[0])                 # Step 2: embed the question
    q /= np.linalg.norm(q)
    scores = CHUNK_VECTORS @ q                                         # Step 3: cosine similarity with every chunk
    best = np.argsort(scores)[::-1][:top_k]                            # highest scores first
    # min_score: below this, nothing is really relevant. Better to return nothing than junk.
    return [(float(scores[i]), KNOWLEDGE[i]) for i in best if scores[i] >= min_score]


# Questions phrased the way customers talk: few or no words in common with the documents.
QUERIES = [
    ("Can I get my money back?",               "returns-1"),
    ("What time do you shut on Saturday?",     "hours-1"),
    ("How do I make my battery live longer?",  "battery-care-1"),
    ("Do you send stuff to Kisumu?",           "delivery-2"),
    ("Can a technician set it up for me?",     "install-1"),
]

if __name__ == "__main__":
    kw_hits = vec_hits = 0
    for query, expected in QUERIES:
        kw = [c["id"] for c in keyword_search(query, top_k=2)]
        vec = vector_search(query)
        kw_ok, vec_ok = expected in kw, expected in [c["id"] for _, c in vec]
        kw_hits += kw_ok
        vec_hits += vec_ok
        print(f"\n👤 {query}   (right answer: {expected})")
        print(f"   🔤 keyword: {'✅' if kw_ok else '❌'} {kw or 'nothing found'}")
        print(f"   🧭 vector:  {'✅' if vec_ok else '❌'} " +
              ", ".join(f"{c['id']} ({s:.2f})" for s, c in vec))

    print(f"\nKeyword search found the right passage: {kw_hits}/{len(QUERIES)}")
    print(f"Vector search found the right passage:  {vec_hits}/{len(QUERIES)}")
    print("\nNote: real systems often use HYBRID search (keyword + vector together), because")
    print("keywords are best for exact things like product codes, and vectors for meaning.")
