# 04. Connecting Agents to the World: RAG, MCP, A2A, Skills

| | Connects the agent to... | One line |
|---|---|---|
| **Tools** | functions | The model asks, my code acts |
| **RAG** | documents | Search first, then answer from what was found |
| **MCP** | tools and data (standard plug) | Write tools once, any agent can use them |
| **A2A** | other agents | Agents discover each other and swap tasks |
| **Skills** | know-how | Instructions loaded only when needed |

## RAG (Retrieval-Augmented Generation)
1. **Retrieve** the few passages that match the question.
2. **Augment** the context with only those passages.
3. **Generate** an answer from them, and nothing else.

- Split documents into **chunks** first; retrieve chunks, not whole documents.
- Search by **keywords** (simple; my demo) or by **meaning** with embeddings + a vector DB.
- **Agentic RAG:** search is a tool, and the model picks its own search words
  (the customer said "Mombasa"; Claude searched "delivery outside Nairobi").
- Keep **source ids** with every passage, so answers can be traced and graded.
- RAG alone doesn't stop guessing; the **grounding rule** in the system prompt does.
- **Demo:** [../concepts/rag_demo.py](../concepts/rag_demo.py)

## MCP (Model Context Protocol)
A standard way to connect an agent to tools and data. An **MCP server** exposes:
- **Tools** (actions), **resources** (data to read), **prompts** (templates).

Any MCP-compatible host (Claude Code, Claude Desktop, my own agent) can use it.
One standard plug instead of a custom adapter per tool.
- **Demo:** [../roadmap/step4_mcp_server.py](../roadmap/step4_mcp_server.py) + `step4_mcp_agent.py`

## A2A (Agent2Agent)
An open protocol for agents built by **different teams or vendors** to find each other,
describe their skills and exchange tasks.

| | MCP | A2A |
|---|---|---|
| Connects | Agent to tools and data | Agent to agent |
| Example | An agent reads a database through an MCP server | A travel agent asks a hotel agent to book a room |
| Main concepts | Tools, resources, prompts | Agent card (skills), tasks, messages |

## Skills and plugins
- **Skill** = a folder of instructions (and scripts) loaded **only when needed**. Until then,
  only its name and a one-line description sit in the context. It's **procedural memory**.
- **Plugin** = a package that bundles skills, commands, MCP servers and hooks for one-step install.
