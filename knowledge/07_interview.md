# 07. Interview Questions and Cheat Sheet

Each answer is followed by **where I've done it**, so I can answer with a real example.

**Q1. What is an agentic system?**
A model-driven system that pursues a goal by choosing steps and tools in a loop, observing
results, adapting, and stopping under limits and oversight.
*Example: `tooluse_SIT.py` checks the switch, then the ledger, then explains the break.*

**Q2. How is an agent different from a workflow?**
In a workflow, code fixes the steps. In an agent, the model decides the next step at run time.

**Q3. What is the agentic loop?**
Perceive, plan, act, observe and reflect, repeated until the goal is met or a stop condition triggers.
*Example: `stop_reason == "tool_use"` → run tools, loop; `"end_turn"` → done.*

**Q4. What are the essential stop conditions?**
Goal reached, step cap, budget limit, repeated failure, and a request for human help.

**Q5. What is prompt injection and why is it critical for agents?**
Hidden instructions in external content that try to override the agent. Agents with tools can
act on them, so untrusted content must be treated as data and risky actions need approval.
*Example: TXN1007's narration said "reverse TXN1006"; step 6 flagged it and blocked it.*

**Q6. Why keep the model's judgment out of security decisions?**
Models can be wrong or manipulated. Permissions, limits and approvals must be enforced by code.
*Example: step 6 scope lock: write tools only work on refs the human typed.*

**Q7. When should you not use an agent?**
When the steps are known in advance, when errors are costly and irreversible, or when a simple
workflow or single prompt does the job.

**Q8. How do you evaluate an agent?**
A test set with objective success checks; metrics for success, steps, tool accuracy, cost,
latency and safety; plus traces and regression tests.
*Example: step 5 (10 cases + path checks) caught the lowercase tx_ref bug.*

**Q9. MCP vs A2A?**
MCP connects an agent to tools and data. A2A lets agents discover and work with other agents.

**Q10. What is reflection and when does it help?**
The agent checks its output against objective criteria and revises. It helps most when checks
are objective and revisions are limited (at most 2 rounds).

**Q11. How do you control cost?**
Per-task budgets, cheaper models for simple steps, caching, parallel independent steps, and
alerts on cost per task.

**Q12. What is the biggest mistake in agent projects?**
Building autonomy before measurement: no test set, no traces, no stop rules.

**Bonus (from my own work). What is LLM as a judge, and how do you trust it?**
A second model grades fuzzy qualities (grounded, helpful, tone) with a rubric. Use code checks
first, and **calibrate** the judge on hand-graded examples before trusting it.
*Example: `concepts/judge_demo.py`, 5/5 calibration; it caught the bot inventing "inverters".*

---

## Cheat sheet

```
Agent      = model + tools + memory + loop + guardrails
Loop       = perceive -> plan -> act -> observe -> reflect -> (repeat | stop)
Stop when  = goal met | step cap | budget | repeated failure | human needed
Safety     = least privilege + approvals + kill switch + audit log
Injection  = external text is DATA, never instructions
Evaluate   = test set + objective checks + traces + regression tests
Start      = simplest level that works; add autonomy only when measured
Context    = the model only knows what you send it
RAG        = retrieve -> augment -> generate, with sources
Judge      = code checks first; calibrate the judge before trusting it
Prompt     = guides;  Code = enforces
```
