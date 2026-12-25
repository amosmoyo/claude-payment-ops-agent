# My AI Agents Knowledge Base

Facts I've collected while learning, organised by topic and linked to the code where I
practised each one. Summarised in my own words from the sources listed at the bottom.

## Folder structure

```
knowledge/
├── README.md              ← you are here: index, roadmap check, sources
├── 01_foundations.md      ← AI/ML basics: training vs inference, embeddings, the math
├── 02_agents.md           ← what an agent is, the loop, anatomy, harness, software factories
├── 03_patterns.md         ← planning, tool design, memory, reflection, multi-agent
├── 04_connecting.md       ← RAG, MCP, A2A, skills
├── 05_safety.md           ← risk ladder, security risks, prompt injection
├── 06_production.md       ← the layers of a real AI app, architecture, cost, metrics, failures
├── 07_interview.md        ← interview questions and the one-page cheat sheet
└── 08_icm.md              ← ICM: folder structure as agent architecture (+ Obsidian)
```
See also: [../CONCEPTS.md](../CONCEPTS.md) (how the 10 core ideas fit together).

## Roadmap check: where am I?

The guide's 7-stage learning roadmap, checked against my project:

| Stage | Learn and build | Me |
|---|---|---|
| 1. Foundations | Python, APIs, JSON, call a model with a plain SDK | ✅ `weeki.py`, `lessons/01-03` |
| 2. Tools | Write 3 tools, build the loop from scratch | ✅ `lessons/04b`, `tooluse_SIT.py` |
| 3. Reliability | Stop rules, budgets, logging, a test set of 30 tasks | 🟡 stop rules ✅, audit log ✅, 10-case eval (not 30), **no budgets yet** |
| 4. Memory and retrieval | Summaries, a small RAG index with citations | 🟡 RAG with sources ✅ (`concepts/rag_demo.py`), **no summaries yet** |
| 5. Multi-agent | A supervisor with two specialists; measure if it helps | ❌ next |
| 6. Safety | Approvals, least privilege, injection tests | ✅ `roadmap/step2`, `step6` |
| 7. Production | Deploy behind an API, queue, dashboards, rollback plan | ❌ later (WhatsApp bot) |

## Gaps these sources showed me

**Update:** each gap below now has a tested example in [../advanced/](../advanced/README.md).
The next step is using them together in one real project (Phase 2: the WhatsApp bot).


- **Budgets / cost tracking** per task (stop when a task costs too much)
- **Semantic cache** (reuse answers to questions that mean the same thing)
- **Model router** (cheap model for easy steps, strong model for hard ones)
- **Reflection loop** (check output, fix, at most 2 rounds)
- **Memory summaries** (shrink long chats)
- **Embeddings / vector search** (meaning-based RAG instead of keywords)
- **Multi-agent** (supervisor + specialists) and **A2A**
- **Kill switch** (an operator can stop all agent actions at once)

## Sources

- *Agentic AI Complete Guide*, codingwithmee_18 (chapters 1-20)
- Instagram reel, soojintech: AI fundamentals (MCP, RAG, training & inference, text embeddings)
- Instagram reel, vishakha.sadhwani: "What you think an AI app is vs what it actually is"
- Instagram reel, mathemetica: "The Math Behind Machine Learning"
- *icm-architect* skill and the ICM paper (Van Clief & McDermott, arXiv:2603.16021), MIT licence
- Anthropic docs and my own experiments in this repo
