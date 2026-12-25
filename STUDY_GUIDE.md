# Study Guide: Building AI Agents with Claude (Python)

A hands-on course, built while learning. Each topic has a short explanation, the file(s) to
run, and something to try. Work through the parts in order: each one builds on the last.
Each part ends with **Resources**: official docs to read next (all links checked December 2026).

**Running example:** most files use one of two small fake businesses:
- a **payment reconciliation** assistant (switch vs. core-banking ledger, transactions `TXN1001`-`TXN1007`)
- **SunPoa Solar**, a solar shop with a WhatsApp-style assistant

---

## Repository Map (folder structure)

```
Agentic/
├── STUDY_GUIDE.md          ← you are here
├── README.md               ← project overview and progress log
├── CONCEPTS.md             ← how the 10 core ideas fit together
├── .env                    ← your API key (never committed)
├── .gitignore              ← keeps .env, chat histories and logs out of git
│
├── weeki.py, week1test.py, week1stream.py   ← Part 1: first steps
├── tooluse_SIT.py          ← Part 2: the agent loop, written by hand
├── tooluse_beta.py         ← Part 2: the same agent with the SDK Tool Runner
├── tooluse_structured.py   ← Part 3: structured outputs
│
├── lessons/                ← Parts 1-2: tutorial lessons 01-06 + README
├── roadmap/                ← Parts 4-6: approval, audit log, MCP, evals, security
│   └── payment_systems.py  ←   the shared fake bank (TXN1001-TXN1007)
├── concepts/               ← Parts 5-6: RAG and LLM-as-a-judge on the SunPoa shop
│   └── shop_data.py        ←   the shared fake shop
├── advanced/               ← Parts 5, 6, 7, 8, 9: one example per advanced skill
│   └── 09_icm_workspace/   ←   an ICM pipeline (folders as agent architecture)
└── knowledge/              ← theory notes 01-08 (read alongside the code)
```
Folders you won't see on GitHub: `CHAT/` (personal chat histories), `roadmap/logs/` and
`advanced/logs/` (generated logs).

---

## Part 0: Setup

1. Install Python 3.11+ and the packages:
   ```bash
   pip install anthropic python-dotenv pydantic "mcp[cli]" fastapi uvicorn httpx fastembed numpy
   ```
2. Get an API key from the Claude Console and put it in a file named `.env` in this folder:
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   ```
   Never commit `.env` (it's already in `.gitignore`).
3. Run everything from this folder, for example `python lessons/01_first_call.py`.
4. **Cost:** most scripts cost under one US cent per run. Evals and judges make more calls (a few cents).
5. **Windows:** the scripts call `sys.stdout.reconfigure(encoding="utf-8")` so emojis print correctly.

**Resources:**
- [Claude Console (API keys, credits, usage)](https://platform.claude.com/)
- [Anthropic Python SDK on GitHub](https://github.com/anthropics/anthropic-sdk-python)
- [Models overview (current model ids)](https://platform.claude.com/docs/en/about-claude/models/overview)
- [Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

---

## Part 1: Foundations

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| First API call | [lessons/01_first_call.py](lessons/01_first_call.py), [weeki.py](weeki.py) | `messages.create`, system prompt, `response.content`, tokens, `stop_reason` | Set `max_tokens=20` and watch `stop_reason` become `max_tokens` |
| Conversation memory | [lessons/02_conversation.py](lessons/02_conversation.py), [week1test.py](week1test.py) | The API is **stateless**: you re-send the whole history every turn; saving history to JSON | Restart the script and check it remembers you |
| Streaming | [lessons/03_streaming.py](lessons/03_streaming.py), [week1stream.py](week1stream.py) | `messages.stream`, `text_stream`, `get_final_message()` | Compare how fast the first word appears vs. Part 1 |
| Context engineering | [tooluse_beta.py](tooluse_beta.py) (system prompt, history), [advanced/03_memory_summary.py](advanced/03_memory_summary.py) | Deciding exactly what goes into each request: system prompt, history, tools, retrieved data. Too little → guessing; too much → slow, costly, confused | Read [CONCEPTS.md](CONCEPTS.md) section 1 |
| Thinking blocks | [tooluse_beta.py](tooluse_beta.py) (`without_thinking`) | The model's hidden reasoning comes back as `thinking` blocks. They're signed to the exact conversation and system prompt, so if you change the system prompt, strip them from saved history (or you get a 400 error) | Count the block types in a response: `[b.type for b in response.content]` |

**Key idea:** the model only knows what you send it in each request.
**Training vs inference:** the model *learned* once (training, by Anthropic); you only *use* it
(inference). It can't learn your data from a call, so you give it knowledge through the context.
See [knowledge/01_foundations.md](knowledge/01_foundations.md).
Tutorial notes: [lessons/README.md](lessons/README.md)

**Resources:**
- [Messages API reference](https://platform.claude.com/docs/en/api/messages/create)
- [Streaming](https://platform.claude.com/docs/en/build-with-claude/streaming)
- [Extended and adaptive thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking)
- [Build with Claude: feature overview](https://platform.claude.com/docs/en/build-with-claude/overview)
- [Python tutorial: data structures (lists, dicts)](https://docs.python.org/3/tutorial/datastructures.html)

---

## Part 2: Tools and the Agent Loop

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| Tool use | [lessons/04_tool_use.py](lessons/04_tool_use.py) | Tool definitions (`input_schema`), `tool_use` → your code runs it → `tool_result` | Ask something that needs no tool and see that none is called |
| Several tools | [lessons/04b_three_tools.py](lessons/04b_three_tools.py) | The model picks the right tool from its description | Write a 4th tool of your own |
| The agent loop | [lessons/05_agent_loop.py](lessons/05_agent_loop.py), [tooluse_SIT.py](tooluse_SIT.py) | Loop while `stop_reason == "tool_use"`; `max_turns`; errors as `is_error`; rolling back history on failure | Ask about `TXN9999` (doesn't exist) and watch the error handling |
| The SDK Tool Runner | [lessons/06_tool_runner.py](lessons/06_tool_runner.py), [tooluse_beta.py](tooluse_beta.py) | `@beta_tool`, `tool_runner`, `ToolError`, keeping a visible history | Type `history` in `tooluse_beta.py` to see every step |
| The harness | [tooluse_SIT.py](tooluse_SIT.py) (yours), [tooluse_beta.py](tooluse_beta.py) (the SDK's) | Everything around the model: the loop, running tools, memory, limits, guardrails, logging. **The model is the brain; the harness is the body.** Other harnesses: Claude Agent SDK / Claude Code (built-in file and bash tools), Managed Agents (Anthropic hosts the loop and a sandbox) | Point to the loop, the limit and the memory in `tooluse_SIT.py` |
| Agent or not? | theory: [knowledge/02_agents.md](knowledge/02_agents.md) | The 5 levels: chatbot → tool-using LLM → workflow (code decides steps) → agent (model decides) → multi-agent. Start with the lowest level that works | Decide which level each file in Part 1-2 is |

**Key idea:** the model decides; your code executes. `stop_reason` says *whether* to loop; `block.type` says *what* to do.

**Manual loop or Tool Runner?** Use the manual loop when you need to step in between steps
(approvals, logging, validation); use the Tool Runner when you just want the tools run.
Comments in `tooluse_SIT.py` explain each line and the reasons behind it.

**Resources:**
- [Tool use overview](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview)
- [Building effective agents (Anthropic): workflows vs. agents, start simple](https://www.anthropic.com/research/building-effective-agents)
- [Claude Agent SDK (a ready-made harness)](https://code.claude.com/docs/en/agent-sdk/overview)
- [Managed Agents (Anthropic hosts the loop)](https://platform.claude.com/docs/en/managed-agents/overview)
- [Claude Cookbooks: runnable notebooks](https://github.com/anthropics/claude-cookbooks)

---

## Part 3: Structured Outputs

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| JSON that always matches a schema | [tooluse_structured.py](tooluse_structured.py) | `output_config` JSON schema, `strict: True` tools, double-checking with Pydantic, enums | Type `hello` (handled locally, no API call) and `TXN1003` |

**Key idea:** the API makes the JSON valid; Pydantic checks it again before you trust it.

**Resources:**
- [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [Pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/)
- [JSON Schema](https://json-schema.org/)

---

## Part 4: Guardrails, Safety and Security

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| Guardrails in the prompt | [tooluse_beta.py](tooluse_beta.py) (see `SYSTEM_PROMPT`) | Scope, grounding, recommend-only | Ask about football: it should decline |
| Human-in-the-loop | [roadmap/step2_human_in_loop.py](roadmap/step2_human_in_loop.py) | An approval gate before risky actions; default = deny | Ask it to fix `TXN1005`, then answer `n` |
| Audit log | [roadmap/step3_audit_log.py](roadmap/step3_audit_log.py) | Hash-chained, tamper-evident log; masked account numbers | Edit a line in the log, then run `verify` |
| Security hardening | [roadmap/step6_security.py](roadmap/step6_security.py) | Prompt injection, least privilege, tool fingerprints, input validation, scope lock | `python roadmap/step6_security.py --selftest`, then ask about `TXN1007` (it contains a hidden attack) |

Shared fake bank: [roadmap/payment_systems.py](roadmap/payment_systems.py). Overview: [roadmap/README.md](roadmap/README.md)

**Key idea:** the prompt guides, and the code enforces. Never rely on the model alone for security.

**Resources:**
- [Mitigate jailbreaks and prompt injection](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks)
- [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/)
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework)

---

## Part 5: Connecting to Tools and Knowledge

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| MCP (Model Context Protocol) | [roadmap/step4_mcp_server.py](roadmap/step4_mcp_server.py) + [roadmap/step4_mcp_agent.py](roadmap/step4_mcp_agent.py) | A tool server any agent can plug into; the agent contains no tool code | Run the agent; it discovers the tools by itself |
| RAG (retrieval) | [concepts/rag_demo.py](concepts/rag_demo.py) (data: [concepts/shop_data.py](concepts/shop_data.py)) | Search first, answer only from what was found; keyword search; sources traced | `--demo`, then ask "do you sell generators?" (it shouldn't invent any) |
| Embeddings / vector search | [advanced/05_embeddings.py](advanced/05_embeddings.py) | Text turned into vectors; cosine similarity; meaning-based search beats keyword search | Add your own customer-style question to `QUERIES` |
| Skills and plugins | theory: [knowledge/04_connecting.md](knowledge/04_connecting.md) | A **skill** = a folder of instructions (`SKILL.md`) loaded only when needed; a **plugin** bundles skills, commands and MCP servers for one-step install. Example: the *icm-architect* skill in Part 8 | Read a `SKILL.md` and spot what loads first vs. later |
| A2A (Agent2Agent) | theory: [knowledge/04_connecting.md](knowledge/04_connecting.md) | MCP connects an agent to **tools**; A2A connects an agent to **other agents** (agent cards, tasks) | Not built here |

**Key idea:** exact facts → a lookup tool; documents → RAG; reusable tools → MCP.

**Resources:**
- [Model Context Protocol: introduction](https://modelcontextprotocol.io/)
- [MCP specification](https://modelcontextprotocol.io/specification)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [Contextual Retrieval (Anthropic): better RAG](https://www.anthropic.com/research/contextual-retrieval)
- [Embeddings (Claude docs; Claude has no embedding model, it points to Voyage AI)](https://platform.claude.com/docs/en/build-with-claude/embeddings)
- [fastembed (the local embedding library we used)](https://github.com/qdrant/fastembed)
- [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)
- [Agent Skills open standard](https://agentskills.io/)
- [A2A protocol (now at a2aproject, moved from google/A2A)](https://github.com/a2aproject/A2A)

---

## Part 6: Measuring Quality

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| Evals (code-graded) | [roadmap/step5_eval.py](roadmap/step5_eval.py) | A fixed test set, checks on which tools were called, regression testing, exit codes | Break the system prompt on purpose and watch the score drop |
| LLM as a judge | [concepts/judge_demo.py](concepts/judge_demo.py) | Rubric grading for fuzzy things (grounded, helpful, tone); **calibrating** the judge first | Add a bad reply to `CALIBRATION` and see if the judge catches it |
| Reflection loop | [advanced/04_reflection.py](advanced/04_reflection.py) | Check, then fix, at most 2 rounds; testing your checker itself | Change a price in the bad draft |

**Key idea:** check with code first, use a judge for what's left, and measure before you add autonomy.
(The eval caught a lowercase-reference bug; the judge caught the bot inventing a product.)

**Resources:**
- [Define success and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests)
- [Claude Cookbooks (includes evaluation examples)](https://github.com/anthropics/claude-cookbooks)

---

## Part 7: Cost, Speed and Memory

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| Budgets + repeated-failure stop | [advanced/01_budget_and_failures.py](advanced/01_budget_and_failures.py) | Turning `usage` into money; stopping on budget; stopping when the same call fails twice | Lower the budget and watch the graceful stop |
| Prompt caching | [advanced/02_prompt_caching.py](advanced/02_prompt_caching.py) | `cache_control`; caching is a prefix match; reading `cache_read_input_tokens` | Add a timestamp to the system prompt and watch caching break |
| Memory summaries | [advanced/03_memory_summary.py](advanced/03_memory_summary.py) | Compacting old history with a cheap model; safe places to cut the history | Add a new fact to the history and check it survives |
| Model routing | [advanced/03_memory_summary.py](advanced/03_memory_summary.py), [advanced/06_multi_agent.py](advanced/06_multi_agent.py) (`CHEAP_MODEL`) | Use a cheap model (Haiku) for easy jobs like summarising and routing, and the main model (Sonnet) for answers | Compare the two models' prices in `advanced/common.py` |
| Memory types | theory: [knowledge/03_patterns.md](knowledge/03_patterns.md) | Working (the message list), episodic (past runs, logs), semantic (facts, RAG), procedural (instructions, skills) | Find one example of each in this repo |

Shared helpers (prices, `CostTracker`): [advanced/common.py](advanced/common.py)

**Resources:**
- [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [Token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)
- [Pricing (check before trusting the prices in common.py)](https://platform.claude.com/docs/en/about-claude/pricing)

---

## Part 8: Architecture

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| Multi-agent | [advanced/06_multi_agent.py](advanced/06_multi_agent.py) | A cheap router, specialist agents with only the tools they need, handoff to a human | Send a message that could fit two routes |
| Observability | [advanced/07_observability.py](advanced/07_observability.py) | Traces and spans; success rate, steps, cost per task, p50/p95 latency | Open `advanced/logs/traces.jsonl` and find the slowest step |
| ICM (folders as agent architecture) | [advanced/09_icm_workspace/](advanced/09_icm_workspace/AGENTS.md) | Numbered stages, a contract (`CONTEXT.md`) per stage, a check per stage, status on disk, `AGENTS.md` as the entry file (`CLAUDE.md` just points to it) | Run stages 01-02, then ask Claude Code to "run the next stage" |
| ICM forms | theory: [knowledge/08_icm.md](knowledge/08_icm.md) | **Pipeline** (repeating steps), **Record library** (one folder per customer/case), **Knowledge bundle** (the knowledge is the product, e.g. `knowledge/`), **Context map** (an organisation), **System map** (a codebase). Obsidian opens any of them as a linked vault | Decide which form fits a process at your work |
| Software factories | theory: [knowledge/02_agents.md](knowledge/02_agents.md) | Agents as an assembly line for software: spec → plan → code → tests → review → PR → a human merges. Tests are the objective check | Map the stations to Claude Code |
| Planning patterns | theory: [knowledge/03_patterns.md](knowledge/03_patterns.md) | ReAct (what our agents do), plan-and-execute, chain of thought, tree search, task decomposition | Say which pattern `tooluse_SIT.py` uses |

**Key idea:** start with one agent and good tools. Add agents only when an eval shows they help.
**The layers of a real AI app:** frontend, middleware, RAG, semantic cache, model router, tools,
backend, data, inference, observability, evaluation. See [knowledge/06_production.md](knowledge/06_production.md).

**Resources:**
- [Building effective agents: routing, orchestrator-workers, evaluator-optimizer](https://www.anthropic.com/research/building-effective-agents)
- [OpenTelemetry (the standard for traces and spans)](https://opentelemetry.io/docs/)
- [Langfuse (open-source LLM tracing, if you outgrow a JSONL file)](https://langfuse.com/docs)
- [LangGraph (a framework you'll meet; we built without one on purpose)](https://langchain-ai.github.io/langgraph/)
- [ICM paper (Van Clief & McDermott)](https://arxiv.org/abs/2603.16021)
- [Obsidian (open an ICM workspace as a linked vault)](https://obsidian.md/)

---

## Part 9: Deployment

| Topic | Run | You'll learn | Try this |
|---|---|---|---|
| WhatsApp bot as a web service | [advanced/08_whatsapp_app.py](advanced/08_whatsapp_app.py) + tests [advanced/08_test_whatsapp_app.py](advanced/08_test_whatsapp_app.py) | FastAPI webhook, Meta verification, signature check, dedup, memory per customer, STOP/AGENT, masked phone numbers | Run the tests, then `uvicorn 08_whatsapp_app:app --reload --app-dir advanced` and POST to `/chat` |

**How a WhatsApp bot works:**
```
Customer → WhatsApp → Meta Cloud API → POST /webhook (your app) → agent + tools → reply → Meta → Customer
```
**Going live checklist:**
1. Create a Meta developer app, add WhatsApp, get a test `phone_number_id` and access token.
2. Expose your app with a public HTTPS URL (ngrok or cloudflared) and register it as the webhook.
3. Put the 4 settings in `.env` (see the top of `08_whatsapp_app.py`).
4. **Messaging window:** you can reply freely within 24 hours of the customer's last message.
   Outside it, only pre-approved, paid **template** messages are allowed. Meta changes its pricing
   often, so check Meta's current pricing page.
5. **Personal data:** phone numbers and chats fall under data protection law (in Kenya, the Data
   Protection Act). Store as little as you can; mask numbers in logs.
6. Replace the in-memory dicts with a database or Redis before more than one server runs.

**Resources:**
- [FastAPI](https://fastapi.tiangolo.com/)
- [WhatsApp Business Platform (Cloud API)](https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform)
- [WhatsApp pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)
- [Meta webhooks: getting started](https://developers.facebook.com/docs/graph-api/webhooks/getting-started)
- [ngrok](https://ngrok.com/docs/start)
- [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/)
- [Office of the Data Protection Commissioner, Kenya](https://www.odpc.go.ke/)

---

## Troubleshooting: Errors We Actually Hit

| Error / symptom | Cause | Fix |
|---|---|---|
| `Could not resolve authentication method` | `.env` empty or not saved | Put `ANTHROPIC_API_KEY=...` in `.env` and save; call `load_dotenv()` before creating the client |
| `credit balance is too low` | No credits on the account | Add credits in the Claude Console |
| Answer cut off; `stop_reason = max_tokens` | `max_tokens` too small | Raise it; always check `stop_reason` |
| Empty reply | Too little `max_tokens` for thinking + answer (likely) | More `max_tokens`; print `stop_reason` and block types when a reply is empty |
| `404 not_found` for the model | The model was retired (e.g. `claude-sonnet-4-5`) | Use a current model id; keep it in one `MODEL` constant |
| `UnicodeEncodeError` (Windows) | The terminal uses cp1252 | `sys.stdout.reconfigure(encoding="utf-8")` |
| `400: user messages must have non-empty content` | Sending an empty input | Skip empty input: `if not text.strip(): continue` |
| `400: Invalid signature in thinking block` | System prompt changed but old thinking blocks were saved | Strip thinking blocks from saved history |
| `400` about `tool_use` without `tool_result` | History rolled back halfway through a tool turn | Roll back the whole turn: `del messages[turn_start:]` |
| Answer printed twice / no space after "Claude" | Printing both the stream and the final text | Print once; `print("Claude ", end="", flush=True)` |
| `ModuleNotFoundError: mcp.server.fastmcp` | MCP 2.x renamed FastMCP | `from mcp.server.mcpserver import MCPServer` |
| Eval exit code looked wrong | `| tail` hides the real exit code | Run without the pipe, or redirect to a file |

---

## Python and Git Skills Along the Way

- **Lists:** `a + b` makes a new list; `append(x)` adds one item; `extend(xs)` adds many; `+=` extends in place.
  Comments with a table: [tooluse_beta.py](tooluse_beta.py).
- **Paths:** `Path(__file__).parent / "CHAT" / "file.json"` works from any folder.
- **JSON:** `json.loads` / `json.dumps`; `sort_keys=True` for byte-identical output (needed for caching and hashing).
- **Pydantic:** typed models, `Literal`, `field_validator`, `model_validate_json`.
- **Regex:** `re.compile(r"TXN\d{4}")` for input validation.
- **Git:** `.gitignore` for secrets and logs; check `git status` before committing; never commit `.env`;
  `git remote add origin ...` then `git push -u origin main`.

**Resources:**
- [pathlib](https://docs.python.org/3/library/pathlib.html)
- [Pydantic](https://pydantic.dev/docs/validation/latest/get-started/)
- [Pro Git (free book)](https://git-scm.com/book/en/v2)

---

## Not Covered Yet (good next exercises)

- **Semantic cache:** reuse answers to questions that mean the same thing (embeddings + a similarity threshold).
- **Kill switch:** one flag an operator flips to stop all agent actions.
- **A2A:** two agents from different systems working together.
- **Hybrid search:** keyword + vector search combined.
- **Going live:** the WhatsApp bot on a real number, with a database and a 30-case judge eval.
- **One real project end to end:** combine Parts 3-9 into one product (WhatsApp shop bot, or a reconciliation assistant).

---

## Theory to Read Alongside

| Read | When |
|---|---|
| [CONCEPTS.md](CONCEPTS.md) | After Part 2: how the 10 core ideas fit together |
| [knowledge/01_foundations.md](knowledge/01_foundations.md) | Any time: training vs inference, tokens, embeddings, the ML maths |
| [knowledge/02_agents.md](knowledge/02_agents.md) | With Part 2: the loop, stop conditions, the harness |
| [knowledge/03_patterns.md](knowledge/03_patterns.md) | With Parts 2 and 8: planning, tool design, memory, multi-agent |
| [knowledge/04_connecting.md](knowledge/04_connecting.md) | With Part 5: RAG, MCP, A2A, skills |
| [knowledge/05_safety.md](knowledge/05_safety.md) | With Part 4: risk ladder, prompt injection |
| [knowledge/06_production.md](knowledge/06_production.md) | With Parts 7-9: the layers of a real AI app, metrics, failure modes |
| [knowledge/07_interview.md](knowledge/07_interview.md) | At the end: questions and answers, plus a cheat sheet |
| [knowledge/08_icm.md](knowledge/08_icm.md) | With Part 8: ICM and Obsidian |

**Resources:**
- [3Blue1Brown: Neural networks (the ML maths, visually)](https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi)
- [Building effective agents (Anthropic)](https://www.anthropic.com/research/building-effective-agents)
- [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/)

---

## Suggested Pace

| Week | Parts |
|---|---|
| 1 | 0, 1, 2 |
| 2 | 3, 4 |
| 3 | 5, 6 |
| 4 | 7, 8, 9 |

## The Rules That Matter Most

1. The model only knows what you send it (context is everything).
2. The model decides; your code executes.
3. Always check `stop_reason` before trusting a response.
4. The prompt guides; the code enforces.
5. External text is data, never instructions.
6. Every loop needs stop conditions: goal, step cap, budget, repeated failure, human.
7. Measure before you add autonomy, and test your checks too.
8. Start simple: one agent and good tools beat a complex framework.
