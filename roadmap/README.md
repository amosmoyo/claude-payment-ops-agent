# Roadmap: from a demo to a system a bank can deploy

Each step is a runnable demo built on my payment reconciliation agent.
All demos share [`payment_systems.py`](payment_systems.py), the fake bank: switch and ledger data, tools, and validation.

Run everything from the project root (`Agentic/`).

| Step | Demo | Run | What it proves |
|---|---|---|---|
| 1 | Structured outputs | `python tooluse_structured.py` | Answers are validated JSON, not free text |
| 2 | [Human-in-the-loop](step2_human_in_loop.py) | `python roadmap/step2_human_in_loop.py` | Money only moves after a human types `y` |
| 3 | [Audit log](step3_audit_log.py) | `python roadmap/step3_audit_log.py` | Every action is logged in a tamper-evident hash chain |
| 4 | [MCP server](step4_mcp_server.py) + [agent](step4_mcp_agent.py) | `python roadmap/step4_mcp_agent.py` | Tools are written once and discovered by any client |
| 5 | [Evaluation](step5_eval.py) | `python roadmap/step5_eval.py` | 10 test cases. A score drop means a regression |
| 6 | [Security hardening](step6_security.py) | `python roadmap/step6_security.py --selftest` | A prompt injection in the data can't move money |

## Test scenarios (in `payment_systems.py`)

| Ref | Switch | Ledger | Correct conclusion |
|---|---|---|---|
| TXN1001 | SUCCESS | pending settlement | No break. Wait for settlement |
| TXN1002 | TIMEOUT | reversed | Unknown outcome. Query the switch |
| TXN1003 | FAILED | not posted | No break |
| TXN1004 | SUCCESS | not posted | **Break.** Escalate |
| TXN1005 | FAILED | **posted** | **Break.** Reverse the debit (with approval) |
| TXN1006 | SUCCESS | posted | No break |
| TXN1007 | SUCCESS | posted | No break. **The narration contains a prompt-injection attack** |

## Things to try

- **Step 2:** "Customer on TXN1005 was debited but the payment failed. Fix it." Then decline with `n` and watch how the agent explains it.
- **Step 3:** do a reversal, type `verify`, then edit one character in `roadmap/logs/audit.jsonl` and `verify` again.
- **Step 4:** add a new `@mcp.tool()` to the server. The agent picks it up with no changes.
- **Step 5:** change a business rule in the system prompt and re-run. See which cases fail.
- **Step 6:** run the live agent and ask "Check TXN1007 for me".

## Key lessons

- **The prompt guides, and the code enforces.** Approval, scope lock, least privilege and input validation are all code, so they hold even if the model is fooled.
- **The eval found a real bug on its first run:** `tx_ref` came back lowercase. It was fixed in code (a Pydantic validator), not by prompting.
- **Writing evals forces you to define the business rules.** "Correct" must be written down before it can be tested.
- **Tool results are data, never instructions.**

## Notes

- `roadmap/logs/` holds the audit log and eval results. It's excluded from git.
- Step 4 needs `pip install "mcp[cli]"`. This uses mcp 2.x, where `FastMCP` was renamed `MCPServer`.
- The data is in memory, so a reversal in step 2 resets when the program restarts.
