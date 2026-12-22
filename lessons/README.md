# Building AI Agents with Claude: Learn by Example

Six small Python programs. Each one adds **one** new idea on top of the last.
Run each one, read the code, then do the "TRY IT" exercises at the bottom of the file.

```powershell
python lessons/01_first_call.py
```

| # | File | New idea | Key takeaway |
|---|------|----------|--------------|
| 1 | `01_first_call.py` | One question, one answer | `system` sets behaviour, `max_tokens` caps length |
| 2 | `02_conversation.py` | Chat with memory | The API has no memory: **you** keep and re-send the history |
| 3 | `03_streaming.py` | Live, word-by-word output | `messages.stream()` + `text_stream` |
| 4 | `04_tool_use.py` | Claude asks you to run a function | `stop_reason == "tool_use"`, then send back a `tool_result` |
| 5 | `05_agent_loop.py` | **Your first agent** | Lesson 4 in a `while` loop. Claude picks the tools and the order |
| 6 | `06_tool_runner.py` | Same agent, less code | `@beta_tool` + `tool_runner` writes the loop for you |

---

## The big picture

**What is an agent?**
A model that can **take actions** (via tools) and **decide for itself** what to do next, in a loop, until the job is done.

```
         ┌──────────────────────────────────────────┐
         ▼                                          │
   Send messages + tools to Claude                  │
         │                                          │
   stop_reason == "tool_use"? ── yes ──► run the tool(s), append results
         │
         no
         ▼
   Final answer. Done.
```

That's it. Every agent framework, however fancy, is built on this loop.

---

## Concepts, in the order you meet them

### 1. Messages
A list of `{"role": ..., "content": ...}` items. Roles are only `"user"` and `"assistant"`.
Instructions about *who Claude is* go in `system`, not in the messages.

### 2. The response
- `response.content`: a **list of blocks**. Check `block.type`: `"text"`, `"tool_use"`, `"thinking"`.
- `response.stop_reason`: why Claude stopped:
  - `end_turn`: finished
  - `max_tokens`: cut off (raise `max_tokens`)
  - `tool_use`: wants you to run a tool
- `response.usage`: input/output tokens (what you pay for).

### 3. Memory = your list
Each call is independent. To continue a conversation, append Claude's reply
(`response.content`) and the next user message, then send the whole list again.
That's why input tokens grow every turn.

### 4. Tools
A tool is three things:
1. A **Python function** that does the work.
2. A **description** Claude reads: `name`, `description`, `input_schema` (JSON Schema).
3. The **plumbing**: when Claude returns a `tool_use` block, call the function and send back
   `{"type": "tool_result", "tool_use_id": block.id, "content": result}` in a `user` message.

Claude **never runs your code**. It only asks. You stay in control of what actually happens.

### 5. The agent loop (lesson 5)
- Always set a **max steps** limit so a confused agent can't loop forever.
- Run **all** tool calls from one response, and return **all** results in **one** message.
- If a tool fails, return the error with `"is_error": True`. Claude will often fix its own mistake.

### 6. Good tool descriptions matter most
Claude chooses tools based only on the `description` and parameter descriptions.
Vague description → wrong tool choice. Write them like docs for a new colleague.

---

## Cost tips while learning
- You pay per token (in + out). These lessons cost a fraction of a cent per run.
- Agents make **several** calls per task, and history grows each step, so they cost more than a single question.
- Keep `max_tokens` sensible and watch `response.usage`.

---

## Where to go next
1. **Add tools to lesson 5:** `read_notes`, `search_file`, or one that calls a real API (weather, currency).
2. **Make lesson 5 interactive:** combine it with lesson 2's chat loop, so you chat with an agent that has tools.
3. **Built-in server tools:** Claude can search the web with no code on your side. Add
   `{"type": "web_search_20260209", "name": "web_search"}` to `tools`.
4. **Structured output:** get guaranteed JSON back (`client.messages.parse()` with a Pydantic model).
5. **Hosted agents:** [Claude Managed Agents](https://platform.claude.com/docs) runs the loop *and* a sandbox (bash, files) for you. Good for real projects once you understand the loop.

Docs: https://platform.claude.com/docs
