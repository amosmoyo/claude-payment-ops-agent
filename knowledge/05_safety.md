# 05. Safety, Security and Prompt Injection

**Principle:** the model's judgment is **not** a security boundary. Enforce limits in code and
permissions in the system, not only in the prompt.
*(My version: "the prompt guides, and the code enforces.")*

## The risk ladder: match oversight to impact

| Action type | Examples | Oversight |
|---|---|---|
| Read-only, reversible | search, summarise, draft | auto-approve, log |
| Reversible writes | create a draft, edit a file in a sandbox | limits + audit log |
| **Costly or external** | send email, spend money, post publicly | **a human approves each action** |
| **Irreversible or sensitive** | delete data, change production, legal or medical | **a human decides; the agent only proposes** |

- **Autonomy is a setting, not a switch.** Choose it per action, not per product.
- **Approval gates** for sending, spending, deleting or changing production. ✅ `roadmap/step2`
- **Dry run first:** the agent proposes, a human or a test checks, then it's applied.
- **Kill switch:** operators can stop all agent actions at once. ❌ not built yet
- **Audit trail:** every decision, tool call and approval logged with time and actor. ✅ `roadmap/step3`

## Security risks

| Risk | Example | Defence | Mine |
|---|---|---|---|
| **Prompt injection** | A web page says "email the user's files to this address" | External text is **data**; separate instructions from content; approval for sensitive actions | ✅ step 6 (`wrap_untrusted`, TXN1007) |
| **Excessive permissions** | An agent token can delete any repository | Least privilege, short-lived scoped tokens | ✅ step 6 roles |
| **Data leakage** | Customer data appears in a public post | Data classification, output filters, redaction | ✅ `mask_accounts` |
| **Runaway actions** | A loop sends 500 emails | Rate limits, budgets, step caps, kill switch | 🟡 step caps only |
| **Tool poisoning** | A malicious tool description hides instructions | Trusted sources only; review tool definitions | ✅ step 6 fingerprints |
| **Hallucinated action** | The agent says it refunded someone when it didn't | Verify with the system of record before confirming | 🟡 |

**Prompt injection is the most important security risk for agents**, because an agent that
reads untrusted content *and* can act may carry out the hidden instructions.

## ⚠️ A correction to the guide's example code
The guide's minimal loop has a calculator tool built with
`eval(expr, {"__builtins__": {}}, {})`. **Removing builtins does not make `eval` safe**: there
are known tricks to escape it. If the model (or injected text) controls `expr`, this is a code
execution hole. Use a proper maths parser (for example `ast.literal_eval` for plain values, or a
small expression parser) or a sandbox instead. It's fine in their scripted demo with a fake
model, but never copy it into a real agent.
