# 03. Patterns: Planning, Tools, Memory, Reflection, Multi-Agent

## Reasoning and planning patterns

| Pattern | How it works | Good for |
|---|---|---|
| **ReAct** | Alternate Thought → Action → Observation until done | Q&A with tools (**my agents do this**) |
| **Plan-and-execute** | Make a full plan, run each step, re-plan on failure | Long, well-defined tasks |
| **Chain of thought** | Reason step by step before answering | Maths, logic (Claude's **thinking** blocks) |
| **Tree search** | Explore several plans and score them | Puzzles, hard planning |
| **Task decomposition** | Split a big goal into independent sub-tasks | Research and reports |

```python
plan = llm("Break this goal into 3 to 6 concrete steps: " + goal)
results = []
for step in plan:
    result = run_step(step, context=results)     # the step may call tools
    results.append(result)
    if result.failed:
        plan = llm("Re-plan from here. Done so far: " + str(results))
final = llm("Combine the results into an answer: " + str(results))
```
**A plan is a guess.** Keep it short, check each step, be ready to change it.

## Tool design

**A tool is a function the agent may call. The model only *requests* it; my code runs it.**

| Principle | Meaning | In my project |
|---|---|---|
| Clear names and descriptions | The model picks tools by their text | tool `description` fields |
| Typed, minimal inputs | Fewer arguments + enums = fewer mistakes | `strict: True`, `TX_REF_SCHEMA` |
| Short, structured outputs | Return what the next step needs, not whole documents | `json.dumps(record)` |
| Errors as data | A message the model can act on | `is_error: True`, `ToolError` |
| Idempotency | A retry must not double-charge or double-send | `reverse_transaction` refuses if already reversed |
| Least privilege | Separate read tools from write tools | `READ_TOOL_DEFS` / `WRITE_TOOL_DEFS` |

### Tool design checklist
| Question | Good answer |
|---|---|
| Does it do one clear job? | `search_orders`, not `do_anything` |
| Can the model misuse it? | Limits, allow-lists and validation block misuse |
| Is it reversible? | If not, it needs **approval** |
| What does failure look like? | A clear message the agent can act on |

## Memory

| Type | What it holds | Implementation | Mine |
|---|---|---|---|
| **Working** | Current goal, plan, latest results | The message list, trimmed | `messages` / `history` |
| **Episodic** | What happened in past runs | Logs, per-task summaries | `CHAT/*.json`, audit log |
| **Semantic** | Facts and user preferences | Key-value store, vector DB | `shop_data.py` + RAG |
| **Procedural** | How to do things (playbooks) | Versioned instructions, **skills** | system prompts |

- **Summarise old steps** to keep the context small; keep exact tool results only when they matter.
- **Store only verified facts.** A wrong memory misleads every future run.
- **Let users view and delete** stored memories (privacy, e.g. the Kenya Data Protection Act).
- **RAG** gives knowledge that's too big or too private for the prompt.

## Reflection and self-correction
The agent checks its own output and improves it. Works best when the check is **objective**.

1. **Objective checks first:** tests, JSON schema, numbers, links (like my Pydantic validation).
2. **Model critique second:** a second prompt listing concrete problems (like my judge).
3. **Stop rule:** at most 2 rounds, or stop if it gets worse.
4. Costs extra calls; use it where quality matters most.

```python
draft = agent.run(task)
for round in range(2):                  # at most two improvement rounds
    problems = check(draft)             # objective checks: tests, schema, citations
    if not problems:
        break
    draft = agent.run(task + " Fix these problems: " + str(problems))
```

## Multi-agent patterns

| Pattern | How it works | Trade-off |
|---|---|---|
| **Supervisor (hub)** | One boss delegates to specialists and merges results | Clear control; the boss is a bottleneck |
| **Pipeline** | Each agent hands its output to the next | Simple; one slow stage slows everything |
| **Parallel workers** | Independent sub-tasks run at the same time | Faster; needs merge logic and cost control |
| **Debate / critic** | Agents argue or review; a judge picks | More accurate; much more expensive |
| **Handoff** | Transfer the conversation to a specialist | Good for support triage; state must move cleanly |

**Warning:** more agents means more cost, more latency and more ways to fail. Add an agent only
when a separate role **clearly improves results on the eval set**.
WhatsApp bot idea: **handoff**, from a front-desk agent to sales or support, then to a human.
