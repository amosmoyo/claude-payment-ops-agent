# Agentic: Learning to Build AI Agents with Claude

My hands-on learning project: from a first API call to a multi-turn, tool-using
payment reconciliation agent with memory and guardrails.

**New here? Start with the [Study Guide](STUDY_GUIDE.md):** every topic in order, with the file to run for each.

## Project files

| File | What it is |
|---|---|
| `weeki.py` | First API call: system prompt, tokens, `stop_reason` |
| `week1test.py` | Chat with memory, saved to `CHAT/chat_history.json` |
| `week1stream.py` | The same chat, with streaming (word-by-word output) |
| `tooluse_SIT.py` | **Payment reconciliation agent:** manual agent loop (`process_turn`) |
| `tooluse_beta.py` | **The same agent built with the SDK Tool Runner:** full visible chat history and guardrails |
| `tooluse_structured.py` | Roadmap step 1: the agent returns validated JSON reports (structured outputs) |
| `roadmap/` | Roadmap steps 2–6: human-in-the-loop, audit log, MCP, evaluation, security (see `roadmap/README.md`) |
| `advanced/` | One tested example per skill gap: budgets, failure stops, caching, memory summaries, reflection, embeddings, multi-agent, observability, a FastAPI WhatsApp webhook, an ICM pipeline (see `advanced/README.md`) |
| `knowledge/` | My knowledge base: foundations, agents, patterns, RAG/MCP/A2A, safety, production, interview Q&A (see `knowledge/README.md`) |
| `CONCEPTS.md` | Reference guide: how context engineering, RAG, MCP, skills, harness, multi-agent, evals, LLM as a judge and observability fit together |
| `concepts/` | Demos on a fake solar shop: `rag_demo.py` (RAG WhatsApp-style assistant) and `judge_demo.py` (LLM as a judge, with calibration) |
| `lessons/` | Step-by-step tutorial lessons 01–06 (see `lessons/README.md`) |
| `CHAT/` | Saved chat histories (JSON) |

## How to run

```powershell
pip install anthropic python-dotenv
# put ANTHROPIC_API_KEY=sk-ant-... in .env
python tooluse_beta.py
```

In the agents: type a transaction reference (`TXN1001`, `TXN1002`, `TXN1003`),
`history` to see the full conversation, `clear` to reset, `exit` to quit.

---

# My Progress So Far

## 1. Setup
- Created an **API key** in the Claude Console and stored it in `.env`, which `.gitignore` keeps out of git.
- Loaded it with `load_dotenv()`; `anthropic.Anthropic()` finds it by itself.
- Fixed the first errors: an **empty `.env`** (authentication error) and **no credits** (credit-balance error).

## 2. Basic API calls (`weeki.py`, `lessons/01`)
- `client.messages.create(model, max_tokens, system, messages)`
- Message **roles** are only `user` and `assistant`. The persona goes in `system`.
- `response.content` is a **list of blocks**. Check `block.type == "text"` before reading `.text`.
- **`stop_reason`**: `end_turn` means finished, and `max_tokens` means cut off, so raise the limit.
- **`usage`**: input and output tokens, which is what you pay for.

## 3. Memory and chat history (`week1test.py`, `lessons/02`)
- **The API has no memory.** I keep the list of messages and send all of it every time.
- Claude's reply must be appended too, or it forgets.
- Saved history to **JSON** with `load_history()` and `save_history()`, using `Path(__file__)`, `json.loads` and `json.dumps`.
- Input checks: skip empty input to avoid a 400 error.

## 4. Streaming (`week1stream.py`, `lessons/03`)
- `client.messages.stream(...)` with `text_stream` shows the answer word by word.
- Fixed a missing space, a duplicate print, and `flush=True`.
- "Slow" usually means *waiting for the whole answer*, not a slow API.

## 5. Tool use (`lessons/04`, `04b`)
- A tool has three parts: a **Python function**, a **description and schema** for Claude, and **plumbing** to run it.
- **Claude never runs my code.** It asks (`tool_use`), I run it, and I send back a `tool_result` linked by `tool_use_id`.
- Three kinds of tool: a **calculator** (currency), a **data lookup** (students), and an **action** (to-do list).

## 6. Agents: the loop (`lessons/05`, `tooluse_SIT.py`)
- **An agent is tool use inside a loop:** call Claude, run the tools it asks for, repeat until `stop_reason` isn't `tool_use`.
- Built a **fintech reconciliation agent** that compares the payment switch with the core ledger.
- Key ideas:
  - **Two loops:** the outer loop handles questions, the inner loop handles API calls.
  - **`stop_reason`** is the gatekeeper, and **`block.type`** is the selector.
  - Every `tool_use` **must** get a `tool_result`, and errors are sent back with `is_error: True`.
  - A safety cap: `max_turns`.
  - Rolling back a failed turn with `del messages[turn_start:]`.
- **The model decides and the code executes.**

## 7. The Tool Runner (`lessons/06`, `tooluse_beta.py`)
- `@beta_tool` builds the schema from type hints and the docstring.
- `client.beta.messages.tool_runner(...)` runs the loop for me.
- Looping over the runner plus `generate_tool_call_response()` gives a **full visible history**, with `history` and `clear` commands.
- `ToolError` marks expected failures, so no traceback is printed.
- Python details: `+` versus `append` versus `extend`, and why the history only changes **after** a turn succeeds.

### Reference: manual loop or Tool Runner?
 
| Use the **manual loop** when... | Use the **Tool Runner** (`@beta_tool`) when... |
|---|---|
| You need to check or stop things between steps: approvals, audit logs, validation | You just want the tools run and the final answer |
| You want no beta dependency | Less code matters more than control |
| Example: `tooluse_SIT.py`, `tooluse_structured.py`, roadmap steps 2, 3 and 6 | Example: `tooluse_beta.py`, roadmap step 4 (MCP) |

This is why the human-approval gate (step 2) and the audit log (step 3) use the manual loop: they need to step in **between** the tool request and the tool running.

`tooluse_structured.py` uses the manual loop for three reasons:
1. It checks `stop_reason` and runs the Pydantic validation right where the final answer arrives.
2. It has the same shape as `tooluse_SIT.py`, so the only new parts are `output_config` and the validation.
3. Structured outputs (`output_config` and `strict: True`) are a stable feature of `client.messages.create` and need no beta.

**Possible follow-up:** build a `@beta_tool` version of the structured-output agent to compare the two side by side. Check the current SDK docs first for how to combine the Tool Runner with `output_config`.

## 8. Guardrails
- **Soft guardrail, the system prompt:** scope, grounding, and recommend-only. Tested: it now declines off-topic questions and labels its own knowledge.
- **Hard guardrails, in code:** read-only tools, loop limits, input checks. **The prompt guides, and the code enforces.**
- Risks spotted: hallucinated facts, personal data in plain-text history, no user authentication.

## 9. Real-world problems I hit and fixed
| Problem | Lesson |
|---|---|
| `claude-sonnet-4-5` retired → 404 | Models get retired, so keep the name in one constant |
| Empty input → 400 | Validate before you send |
| Tool request left without a result → broken history | Roll back the whole turn on failure |
| Thinking-block signature error after a prompt change | Save only what you need in history |
| Windows `UnicodeEncodeError` | `sys.stdout.reconfigure(encoding="utf-8")` |

## Where I am now
I can build a **working, multi-turn, tool-using agent with memory and guardrails**, both by hand and with the SDK. That's the core of every agent framework.

## Next steps
1. **Structured outputs:** make the agent return a fixed JSON reconciliation report.
2. **A write tool with human approval,** such as `reverse_transaction` that requires a typed "y" before it runs.
3. **MCP:** connect my tools as a reusable server.
4. **Try one framework** (LangGraph or CrewAI) now that I understand what it does underneath.
