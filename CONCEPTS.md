# AI Agent Concepts: How They Fit Together

A reference guide to the 10 core ideas behind real AI agents, using my payment agent
and a WhatsApp shop bot as examples. Demos for RAG and LLM as a judge are in [concepts/](concepts/).

## The big picture: 3 groups

```
 ┌──────────────── WHAT THE MODEL SEES ────────────────┐
 │  Context engineering (the umbrella)                  │
 │     ├─ RAG             → brings in the right facts   │
 │     ├─ Tool calling    → lets the model act          │
 │     ├─ MCP             → plugs tools in from outside │
 │     └─ Skills/Plugins  → loads know-how when needed  │
 └──────────────────────────────────────────────────────┘
                          ↓
 ┌──────────────── WHAT RUNS IT ───────────────────────┐
 │  Agent harness → the loop, memory, limits, guards    │
 │  Multi-agent   → several agents working together     │
 └──────────────────────────────────────────────────────┘
                          ↓
 ┌──────────────── HOW YOU KNOW IT WORKS ──────────────┐
 │  Evals          → test it before release             │
 │  LLM as a judge → grades what code can't             │
 │  Observability  → watch it once it's live            │
 └──────────────────────────────────────────────────────┘
```

**Build the agent (top two groups), then prove and watch it (bottom group).**

---

## Group 1: what the model sees

### 1. Context engineering
Deciding exactly what goes into each request. The model knows only what you send it: the
system prompt, the tools, the history and any data you add. Too little and it guesses.
Too much and it gets confused, slow and expensive.
- **Done:** the guardrailed system prompt, re-sending the history, and stripping thinking blocks from saved history.
- **WhatsApp bot:** send this customer's history and the matching product info, not the whole catalogue.

### 2. Tool calling
The model asks, and your code acts.
- **Done:** `check_switch_status`, `check_core_ledger`, `strict: True`.

### 3. RAG (Retrieval-Augmented Generation)
Search your documents first, then put only the relevant parts into the context. It's how a
bot answers from a 500-page FAQ without sending all 500 pages.
- **Simplest form:** a tool like `search_knowledge(question)` that returns the top 3 matching passages.
  Keyword search is fine to start; meaning-based (vector) search comes later.
- **Demo:** [concepts/rag_demo.py](concepts/rag_demo.py)

### 4. MCP (Model Context Protocol)
A standard socket for tools. You write the tools once as a server, and any agent can use them.
- **Done:** [roadmap/step4_mcp_server.py](roadmap/step4_mcp_server.py)

### 5. Skills and plugins
- A **skill** is a folder of instructions (and sometimes scripts) that the agent loads **only when
  it's needed**, like a manual taken off the shelf. Until then, only its name and a one-line
  description sit in the context. This is context engineering again.
- A **plugin** is a package that bundles skills, commands and MCP servers so you can install them in one go.

## Group 2: what runs it

### 6. Agent harness
All the code around the model: the loop, running tools, memory, the `max_turns` limit,
approvals and logging. The model is the brain; the harness is the body.
- `tooluse_SIT.py` **is** a harness I wrote. The Tool Runner is a harness the SDK writes for me.
  Claude Code is a very large harness.

### 7. Multi-agent
Several agents, each with its own job and its own context, usually with a **router or
orchestrator** in charge.
- **WhatsApp bot:** a router sends "how much is X?" to a sales agent and "my order is late" to a support agent.
- **Warning:** it costs more and is harder to debug. Use it only when one agent truly can't cope.
  Most projects start with **one** agent and good tools.

## Group 3: how you know it works

### 8. Evals
A fixed set of test questions with expected answers, run every time you change something.
- **Done:** [roadmap/step5_eval.py](roadmap/step5_eval.py) (10 cases; it caught the lowercase bug).

### 9. LLM as a judge
Some things code can't grade, such as "was the reply polite?" or "did it answer the actual
question?". A second model grades the reply against a written rubric.
- Use **code grading** when you can (status equals FAILED). Use a **judge** only for the fuzzy things.
- Check the judge against your own grading on a few examples first, because judges can be wrong too.
- **Demo:** [concepts/judge_demo.py](concepts/judge_demo.py)

### 10. AI observability
Seeing what your agent does in production. For every conversation, record the input, each
tool call, the output, the tokens used, the time taken, the cost and any errors.
- My [step 3 audit log](roadmap/step3_audit_log.py) is the start of this. Tools like Langfuse or
  OpenTelemetry add dashboards and searching.
- Evals test **before** release; observability watches **after**. Real failures spotted in
  production become new eval cases.

---

## How they connect in a real loop
```
Build (context + tools + RAG + harness) → Evals + judge → Release
      ↑                                                     ↓
      └──── fix it ← new eval case ← Observability spots a failure
```

## Where I stand

| Done | Partly | Next |
|---|---|---|
| Tool calling, harness, MCP, evals, basic context engineering | Observability (audit log), skills and plugins (seen) | **RAG**, **LLM as a judge**, multi-agent |

**Suggested order:** RAG, then LLM as a judge, then observability, then multi-agent.

---

## Running the demos

```bash
python concepts/rag_demo.py           # chat with the SunPoa Solar assistant (has memory)
python concepts/rag_demo.py --demo    # 4 sample questions, showing the sources used
python concepts/judge_demo.py         # calibrate the judge, then grade the bot
```

| File | What it shows |
|---|---|
| [concepts/shop_data.py](concepts/shop_data.py) | Fake shop: **structured** products (use a lookup tool) and **unstructured** knowledge chunks (use RAG) |
| [concepts/rag_demo.py](concepts/rag_demo.py) | RAG as a tool: keyword search with IDF, Claude picks its own search words, grounding rule, sources traced |
| [concepts/judge_demo.py](concepts/judge_demo.py) | Code checks first, then a judge with a rubric; calibration against hand-graded replies first |

**What the judge found on its first run:** while turning down an off-topic question, the bot said
the shop sells "inverters". It doesn't: the bot listed products from memory without calling a tool.
No code check would catch that. One line added to the system prompt fixed it (5/6 became 6/6).
Lesson: **hallucinations hide in the parts of a reply nobody thought to test.**
