# 06. Production: From Demo to Real System

## What you think an AI app is vs what it actually is
**You think:** Prompt → Model → Answer.
**It actually is:** a stack of layers, each one a place where things can break.

| Layer | Job | In my project / next step |
|---|---|---|
| Frontend | Where the user talks (web, WhatsApp, CLI) | CLIs; WhatsApp later |
| Middleware | Auth, rate limits, routing, webhooks | FastAPI webhook (WhatsApp plan) |
| **Retrieval (RAG)** | Fetch the relevant knowledge | ✅ `concepts/rag_demo.py` |
| **Semantic cache** | Reuse answers to questions that *mean* the same (embeddings) | ❌ |
| **Model router** | Send easy work to a cheap model, hard work to a strong one | ❌ |
| **Tool calling (MCP)** | Let the model act | ✅ everywhere, MCP in step 4 |
| Backend | Business logic, the agent loop | ✅ my loops |
| Data | Databases, documents, history | JSON files, mock data |
| Model inference | The actual call to the model API | ✅ `client.messages.create` |
| **Observability** | Traces, costs, errors | 🟡 audit log |
| **Evaluation** | Tests and graders | ✅ step 5, judge demo |

## Production architecture
```
User / API
   ↓
Gateway (auth, rate limits, quotas)
   ↓
Task queue ──→ Agent workers (stateless, scaled)
                 ├──→ Tool servers (MCP)
                 ├──→ Memory store (DB, vector index)
                 └──→ Model API (routed by task size)
                 ├──→ Approval service (human in the loop)
                 ├──→ Audit log and tracing
                 └──→ Evaluation and monitoring dashboards
```
- Run long tasks in a **queue**; **save state after each step** so a crash can resume.
- Keep workers **stateless**; keep state in a database.
- Put approvals and audit logs in **separate services the agent can't edit**.
- **Version prompts, tools and model names together**, and roll them out gradually ("canaries").
  *(I learned why: `claude-sonnet-4-5` was retired and my code broke with a 404.)*

## Cost, latency and reliability
- **Cost grows with steps:** a 20-step agent can cost 20 times a single call. Budget per task.
- **Cheaper model for simple steps**; the strongest only for planning or hard decisions.
- **Cache** tool results, repeated retrieval and repeated prompt prefixes (prompt caching).
- **Run independent steps in parallel** to cut waiting time.
- **Timeouts and retries with backoff** for every external call; **retry only idempotent actions**.
- **Graceful failure:** when the agent can't finish, it says what it did and what's left, instead of guessing.

## Evaluation and observability metrics
"A demo that works once tells you very little."

| Metric | Tells you |
|---|---|
| Task success rate | Share of test tasks done correctly |
| Steps per task | Efficiency; rising steps often mean confusion |
| Tool-call accuracy | Right tool, right arguments (my step 5 path checks) |
| Cost per task | Tokens and tool costs; set alerts |
| Latency (p50, p95) | Typical and worst-case time to finish |
| Safety violations | Attempted or actual unauthorised actions |
| Human escalation rate | How often a person had to take over |

- Build a **test set of 50-200 realistic tasks** with objective checks (mine has 10 + 6).
- Re-run it on **every change** to prompts, tools or models (regression testing).
- **Trace each run:** inputs, outputs, tool calls, errors, decisions, costs.
- **Review failures weekly** and add them to the test set.

## Common failure modes

| Failure | Symptom | Fix |
|---|---|---|
| Infinite loop | Same tool called again and again | Step cap, repeat detection, stop rule |
| Goal drift | Works on something the user didn't ask | Restate the goal each step; check against it |
| Premature finish | Says "done" without checking | Objective checks before accepting |
| Tool misuse | Wrong tool or arguments | Clearer descriptions, fewer tools, validation |
| Context overflow | Forgets early steps | Summaries, selective memory |
| **Over-confident answers** | **Invented facts or actions** | **Citations, verify against the system of record** (my judge caught "inverters") |
| Silent cost explosion | Bill rises with no visible result | Budgets and per-task cost alerts |

## Case studies (and their guardrails)

| Agent | What it does | Guardrails |
|---|---|---|
| Customer support | Reads the ticket, looks up the order, checks policy, refunds below a limit, escalates the rest | Policy limits in code, approval above the threshold, audit trail, escalate when unsure |
| Coding | Reads the repo, plans, edits, runs tests, fixes, opens a PR | Sandbox, tests as the check, human review before merging |
| Research | Searches, reads, extracts claims, cross-checks, writes a cited report | Each claim linked to a source; contradictions flagged, not hidden |
| Sales operations | Enriches leads, drafts outreach, updates the CRM after a rep approves | Drafts only, no sending without approval; rate limits |
| Data quality | Monitors pipelines, spots anomalies, proposes fixes, opens tickets | Proposes in a branch; never writes to production tables |

My payment agent is the **support** pattern: read-only checks, a reversal only with approval, an audit trail.

## Frameworks and tools

| Category | Examples | When to consider |
|---|---|---|
| Plain code | My own loop with the SDK | Learning, small systems, full control (**me now**) |
| Graph orchestration | LangGraph | Complex branching, state, human checkpoints |
| Role-based teams | CrewAI, AutoGen | Prototyping multi-agent teams |
| Provider agent SDKs | Claude Agent SDK, OpenAI Agents SDK | Staying close to one provider's features |
| Tool protocols | MCP servers | Reusing tools across many hosts |
| Observability | Langfuse, LangSmith, OpenTelemetry | Tracing and evaluation in production |

"Frameworks change quickly. Learn the loop, tools, memory and guardrails first; then a framework
is a convenience, not a crutch."
