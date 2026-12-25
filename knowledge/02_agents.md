# 02. Agents: What They Are and How They're Built

## Definition
An **agentic system** is a model that can **act, observe and adapt inside a loop, with limits
and oversight**. The key word is *agency*: the system decides what to do next.

**Formula:** `Agent = model + tools + memory + loop + guardrails`

**What it is not:**
- **Not magic.** Every part (model, loop, tools, guardrails) can fail.
- **Not always the right choice.** A fixed script or a single prompt is cheaper, faster and more predictable.
- **Not fully autonomous by default.** Good systems keep humans in control of risky actions.

## The 5 levels (move up only when the simpler level fails)

| Level | Who decides the steps? | Typical use | Predictability | My example |
|---|---|---|---|---|
| Chatbot | Nobody, it just answers | FAQs, chat | High | `week1test.py` |
| Tool-using LLM | Model picks one tool for one request | Look up an order | High | `lessons/04_tool_use.py` |
| Workflow | **The developer**, in code | Invoice processing | Very high | `roadmap/step5_eval.py` runner |
| Agent | **The model**, in a loop | Research, debugging | Medium | `tooluse_SIT.py` |
| Multi-agent | Several agents split the work | Big projects with roles | Lower | not yet |

**Rule of thumb:** start with the lowest level that works. Anthropic recommends simple,
composable patterns over complex frameworks, because every layer adds ways to fail.

## The agentic loop
```
Perceive → Plan → Act → Observe → Reflect ─┐
(goal,     (break   (tool    (result,  (good     │
 memory)    into     call)    error)    enough?)  │
    ↑        steps)                                │
    └───────────── not done: re-plan ──────────────┘
```
In my code: `stop_reason == "tool_use"` = keep looping; `"end_turn"` = done.

### Stop conditions every loop needs
| Stop when | In my code |
|---|---|
| **Goal reached** (and the result passes a check) | `end_turn` + Pydantic validation in `tooluse_structured.py` |
| **Step limit** | `max_turns` / `max_iterations` |
| **Budget** (tokens, money or time) | ❌ not yet |
| **Repeated failure** (same tool + same args fails twice) | ❌ not yet |
| **Human needed** (risky action or unsure) | approval gate in `roadmap/step2` |

## Anatomy of an agentic system

| Component | Job | Failure if weak |
|---|---|---|
| Reasoning model | Understands the goal, plans, decides | Wrong plans, skipped steps |
| Planner / loop control | Tracks steps, limits, state | Infinite loops, lost progress |
| Memory | Keeps what matters across steps and sessions | Forgets goals, repeats work |
| Tools | Read data or change the world | Wrong arguments, unsafe actions |
| Guardrails | Permissions, output checks, approvals | Harmful or costly actions |
| Observability | Logs every step | Can't explain failures |

Outside the runtime: other agents (via A2A or handoff) and protocols (MCP for tools and data).

## The harness
The **harness** is everything around the model: the loop, tool execution, memory, limits,
guardrails, approvals and logging. **The model is the brain; the harness is the body.**

| Harness | Who writes the loop | Example |
|---|---|---|
| My own loop | Me | `tooluse_SIT.py`, `tooluse_structured.py` |
| SDK Tool Runner | The Anthropic SDK | `tooluse_beta.py` |
| Claude Agent SDK / Claude Code | Anthropic (a huge harness with file, bash and search tools) | Claude Code itself |
| Managed Agents | Anthropic, hosted in the cloud with a sandbox | not used yet |

Most of an agent's quality comes from the harness, not the model: the same model is safe in a
good harness and dangerous in a bad one.

## Software factories
A **software factory** uses agents as an **assembly line that produces software**:
```
spec → plan → write code → run tests → fix failures → review → pull request → human merges
```
- Each station is an agent (or one agent in a loop) inside a harness. **Tests are the objective
  quality check**, like the judge and evals in my `concepts/` demos.
- The guide's "coding agent" case study is one station of this: it reads the repo, plans, edits,
  runs tests, fixes, and opens a PR. Guardrails: a **sandbox**, **tests as the check**, **human
  review before merging**.
- Same principles as everything else: least privilege, approvals for irreversible steps,
  observability, and measuring before adding autonomy.
- Claude Code is an example of a harness used this way.
