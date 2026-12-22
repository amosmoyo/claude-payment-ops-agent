"""
STEP 2 - HUMAN-IN-THE-LOOP
==========================
The agent can now CHANGE money (reverse_transaction), so it must never act alone.

Rule: low-risk actions (reading) run automatically.
      high-risk actions (moving money) PAUSE and wait for a human to type 'y'.

Where the approval lives matters:
  - NOT in the system prompt ("please ask before reversing")  -> soft, can be talked around
  - IN THE CODE, between Claude's request and the function call -> hard, cannot be skipped
Claude can only ASK for reverse_transaction. Our loop decides whether it runs.

Try:  python roadmap/step2_human_in_loop.py
      Ops User > Customer on TXN1005 says the payment failed but they were debited. Fix it.
      (the agent investigates, proposes a reversal, and waits for your 'y')
"""
import sys
from dotenv import load_dotenv
import anthropic

from payment_systems import ALL_TOOL_DEFS, TOOL_FUNCTIONS, WRITE_TOOLS, SWITCH, LEDGER, normalize_ref

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

SYSTEM_PROMPT = (
    "You are a Tier-2 Payment Operations Assistant for internal bank staff. "
    "Always check BOTH the switch and the core ledger before concluding anything. "
    "If the switch shows a payment FAILED but the ledger shows it POSTED, the customer was "
    "debited for a failed payment: call reverse_transaction with a clear reason. "
    "Every reversal is reviewed by a human operator, who may decline it. If declined, "
    "do not retry - explain what the operator should do next. "
    "State transaction facts only from tool results."
)


# =====================================================================
# THE APPROVAL GATE
# Called by the loop for every WRITE tool, BEFORE the function runs.
# Returns True only if the operator explicitly types 'y'. Anything else
# (Enter, 'n', 'yes please', a typo) counts as NO. "Default deny" is the safe
# choice: a mistake should leave money where it is, not move it.
# =====================================================================
def ask_approval(tool_name: str, tool_input: dict) -> bool:
    ref = normalize_ref(tool_input.get("tx_ref", ""))
    switch = SWITCH.get(ref, {})
    ledger = LEDGER.get(ref, {})

    # Show the human EVERYTHING they need to decide, from the systems themselves -
    # not Claude's summary. The operator should verify, not just trust the agent.
    print("\n" + "!" * 60)
    print("  APPROVAL REQUIRED - this action moves money")
    print("!" * 60)
    print(f"  Action : {tool_name}")
    print(f"  Ref    : {ref}")
    print(f"  Amount : {switch.get('amount', '?')} {switch.get('currency', '')}  via {switch.get('rail', '?')}")
    print(f"  Switch : {switch.get('status', 'NOT FOUND')}")
    print(f"  Ledger : posted={ledger.get('posted')}  hold={ledger.get('hold_status')}")
    print(f"  Reason given by agent: {tool_input.get('reason', '(none)')}")
    print("!" * 60)

    try:
        answer = input("  Approve? Type 'y' to approve, anything else to decline: ")
    except EOFError:
        answer = ""                       # no human available -> decline
    approved = answer.strip().lower() == "y"
    print(f"  -> {'APPROVED' if approved else 'DECLINED'} by operator\n")
    return approved


# =====================================================================
# THE AGENT LOOP (same shape as process_turn in tooluse_SIT.py)
# The ONLY new part is the `if block.name in WRITE_TOOLS` check.
# =====================================================================
def process_turn(messages: list, max_turns: int = 8) -> str:
    for turn in range(1, max_turns + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=ALL_TOOL_DEFS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  [agent wants] {block.name}({block.input})")

            # ---- HUMAN-IN-THE-LOOP CHECKPOINT ----
            # A write tool only runs if a human says yes. If they say no, Claude still
            # gets a tool_result (every tool_use needs one) saying it was declined,
            # so it can explain the situation instead of pretending it worked.
            if block.name in WRITE_TOOLS and not ask_approval(block.name, block.input):
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": "DECLINED: the human operator did not approve this action. Nothing was changed.",
                    "is_error": True,
                })
                continue

            try:
                output = TOOL_FUNCTIONS[block.name](**block.input)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
                print(f"  [result]      {output}")
            except Exception as exc:
                # Business-rule failures (e.g. "already reversed") come back here too.
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": f"Error: {exc}", "is_error": True})
                print(f"  [error]       {exc}")

        messages.append({"role": "user", "content": tool_results})

    raise RuntimeError("Agent exceeded maximum allowed tool iterations.")


def main():
    print("=" * 60)
    print("STEP 2 - Human-in-the-loop payment agent")
    print("Try: 'Customer on TXN1005 was debited but the payment failed. Fix it.'")
    print("Type 'exit' to quit.")
    print("=" * 60)
    messages = []
    while True:
        try:
            user_input = input("\nOps User > ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            break
        turn_start = len(messages)
        messages.append({"role": "user", "content": user_input})
        try:
            print(f"\nAgent > {process_turn(messages)}")
        except Exception as e:
            print(f"\n[Error] {e}")
            del messages[turn_start:]          # roll back the failed turn


if __name__ == "__main__":
    main()
