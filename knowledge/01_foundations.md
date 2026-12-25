# 01. Foundations: How the Model Itself Works

You don't need this math to *build* agents, but it explains *why* models behave as they do.

## Training vs inference

| | Training | Inference |
|---|---|---|
| What | The model **learns** from huge amounts of text by adjusting billions of numbers (weights) | The trained model **answers** a request; the weights don't change |
| Who does it | Anthropic, OpenAI... (months, huge cost) | **Me**, every time I call `client.messages.create` |
| Cost | Millions of dollars, once | A few cents per call, paid per token |
| Consequence | The model's knowledge stops at its training date | It knows nothing about *my* business unless I put it in the context |

**Why this matters for agents:** because the model can't learn my data at inference time, I
give it knowledge through the **context**: system prompt, history, tool results and RAG.
That's why context engineering is the main skill.

## Tokens
Models read and write **tokens** (word pieces, roughly 3/4 of a word). Pricing, limits
(`max_tokens`) and context size are all counted in tokens. I've seen this since `weeki.py`
(`usage.input_tokens`, `usage.output_tokens`).

## Text embeddings
An **embedding** turns text into a list of numbers (a vector) that captures its **meaning**.
Texts with similar meaning get vectors that sit close together.

```
"refund my money"   → [0.12, -0.80, 0.33, ...]  ┐ close together:
"I want money back" → [0.10, -0.78, 0.35, ...]  ┘ same meaning, different words
"solar panel price" → [0.91,  0.20, -0.40, ...]   far away: different meaning
```
- Used for **vector search** (meaning-based RAG), **semantic cache** and clustering.
- Closeness is measured with **cosine similarity** or **distance** (same idea as the KNN formula below).
- My `concepts/rag_demo.py` uses **keyword** search instead: "refund" only matches "refund".
  With embeddings, it would also match "money back". Only `search()` would change.
- Claude itself doesn't make embeddings; you use a separate embeddings model (Anthropic
  recommends Voyage AI).

## The math behind machine learning (the 9 classic methods)

| Method | Idea in one line | Where it shows up for me |
|---|---|---|
| **Linear regression** | Fit a straight line: `f(x) = Σ wᵢxᵢ + b` | The basic "weighted sum" inside every neuron |
| **Logistic regression** | Squash that sum into a probability 0-1 with the sigmoid `1/(1+e^-x)` | Yes/no classifiers |
| **Perceptron** | Weighted sum, then `sign()`: output +1 or -1 | The ancestor of neural networks |
| **Neural networks** | Many perceptrons in layers with a non-linear σ between them | **LLMs are giant neural networks** (transformers) |
| **Gradient descent** | Learn by nudging weights downhill on the error: `θ ← θ − α·∇error` | **How LLMs are trained** (training, above) |
| **K nearest neighbour** | Classify by the k closest examples, using distance `√Σ(x−y)²` | Same idea as **vector search** in RAG |
| **Naive Bayes** | Probability of a class given the words, using Bayes' rule | Old-school spam filters |
| **Support vector machines** | Find the widest boundary between two classes | Classic classification |
| **Principal components (PCA)** | Squash many dimensions into the few that matter most | Visualising embeddings in 2D |

**The chain to remember:** weighted sum → neuron → neural network → trained by gradient
descent → LLM. Embeddings + distance (KNN idea) → vector search → RAG.
