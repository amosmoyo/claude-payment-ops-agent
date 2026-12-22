"""
Payment Operations Reconciliation Agent (Tool Runner version)
============================================================
Same domain logic as tooluse_SIT.py, but the SDK handles the agent loop.
"""
import sys
import json
from pathlib import Path
from dotenv import load_dotenv
import anthropic
from anthropic import beta_tool
# ToolError = an EXPECTED tool failure (e.g. "not found"). The runner sends it to Claude
# as is_error=True WITHOUT printing a traceback. Plain exceptions (real bugs) still get logged.
from anthropic.lib.tools import ToolError

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

# =====================================================================
# --- 1. Domain Tools (Simulated Fintech APIs) ---
# The @beta_tool decorator generates the JSON schema from type hints
# and the docstring. No manual `tools = [...]` list needed.
# =====================================================================

@beta_tool
def check_switch_status(tx_ref: str) -> str:
    """Check the real-time status of a transaction on the external payment switch or mobile money rail.

    Args:
        tx_ref: Unique transaction reference ID, e.g., TXN1001
    """
    mock_switch = {
        "TXN1001": {"status": "SUCCESS", "amount": 5000, "currency": "KES", "rail": "M-PESA"},
        "TXN1002": {"status": "TIMEOUT", "amount": 12000, "currency": "ETB", "rail": "ETHSWITCH"},
        "TXN1003": {"status": "FAILED", "amount": 250000, "currency": "UGX", "rail": "MTN_MOMO", "reason": "INSUFFICIENT_FUNDS"},
    }
    record = mock_switch.get(tx_ref.strip().upper())
    if not record:
        raise ToolError(f"Transaction reference '{tx_ref}' not found on switch.")
    print(f"  [tool] check_switch_status({tx_ref}) -> {record['status']}")
    return json.dumps(record)


@beta_tool
def check_core_ledger(tx_ref: str) -> str:
    """Check whether a transaction has been posted or reversed in the core banking ledger.

    Args:
        tx_ref: Unique transaction reference ID, e.g., TXN1001
    """
    mock_ledger = {
        "TXN1001": {"posted": False, "account": "0110928374", "hold_status": "PENDING_SETTLEMENT"},
        "TXN1002": {"posted": False, "account": "0110928374", "hold_status": "REVERSED"},
        "TXN1003": {"posted": False, "account": "0220481920", "hold_status": "NONE"},
    }
    record = mock_ledger.get(tx_ref.strip().upper())
    if not record:
        raise ToolError(f"No ledger entry found for '{tx_ref}'.")
    print(f"  [tool] check_core_ledger({tx_ref}) -> hold={record['hold_status']}")
    return json.dumps(record)


# =====================================================================
# --- 2. System Prompt ---
# =====================================================================
# ORIGINAL prompt (kept for reference). Problem seen in testing: it had no topic
# boundary or grounding rule, so it answered sports trivia and stated unverified
# facts from memory.
# SYSTEM_PROMPT = (
#     "You are a Tier-2 Payment Operations Assistant. "
#     "If the user provides a transaction reference (or asks about a transaction), "
#     "always cross-check both the external switch status and the core banking ledger "
#     "before recommending reconciliation actions. "
#     "If the user has not provided a reference yet, politely ask for the transaction reference ID "
#     "or customer details so you can investigate."
# )

# NEW prompt with guardrails:
#   SCOPE     -> stay on payment operations, decline off-topic questions
#   GROUNDING -> transaction facts only from tools; flag own knowledge and uncertainty
#   ACTIONS   -> recommend only; a human approves (the tools are read-only anyway)
SYSTEM_PROMPT = (
    "You are a Tier-2 Payment Operations Assistant for internal bank staff. "
    "SCOPE: only help with payment operations: transaction investigation, reconciliation, "
    "switch and ledger status. For anything else (sports, general trivia, etc.), politely say "
    "it's outside your scope and ask for a transaction reference. "
    "GROUNDING: state transaction facts ONLY from tool results. Never guess statuses, amounts "
    "or accounts. If you explain a general payments concept from your own knowledge, say so "
    "clearly, and if you're not sure, say you're not sure. "
    "ACTIONS: you cannot post, reverse or refund. Recommend actions for a human to approve. "
    "When a transaction reference is given, always cross-check both the switch and the core ledger."
)


# =====================================================================
# --- 3. Chat History (FULL record: questions, tool calls, tool results, answers) ---
# Saved to CHAT/beta_chat_history.json after every question, and loaded on start,
# so you can open the file and read exactly how the conversation happened.
# =====================================================================
HISTORY_FILE = Path(__file__).parent / "CHAT" / "beta_chat_history.json"


# Why thinking blocks are NOT kept in history
# ------------------------------------------
# claude-sonnet-5-5 thinks before answering and returns "thinking" blocks with a
# cryptographic `signature`. Each block is BOUND to the exact conversation it was made
# in, including the system prompt. Change the prompt (or model) and every saved block
# becomes invalid, and the API rejects the whole request with a 400:
#   "Invalid `signature` in `thinking` block ... The `system` prompt differs ..."
# Their text is empty by default on this model, so dropping them loses nothing.
THINKING_TYPES = {"thinking", "redacted_thinking"}


def without_thinking(content: list) -> list:
    """Return the content blocks minus any thinking blocks."""
    return [b for b in content if b.get("type") not in THINKING_TYPES]


def load_history() -> list:
    """Read past messages from the JSON file. Empty or missing file -> empty list.

    Thinking blocks saved by older versions of this script are removed on load,
    so an old history file can't break the conversation.
    """
    if HISTORY_FILE.exists() and HISTORY_FILE.read_text(encoding="utf-8").strip():
        history = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        for msg in history:
            if msg["role"] == "assistant" and isinstance(msg["content"], list):
                msg["content"] = without_thinking(msg["content"])
        return history
    return []


def save_history(history: list) -> None:
    """Write the whole conversation to the JSON file (overwrites it)."""
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def print_message(msg: dict, show_text: bool = True) -> None:
    """Show one message in a readable form - this is how you 'see' the conversation.

    show_text=False is used for the live view, so the answer isn't printed twice.
    """
    if isinstance(msg["content"], str):                      # a plain typed question
        print(f"  [{msg['role']}] {msg['content']}")
        return
    for block in msg["content"]:                             # a list of blocks
        kind = block["type"]
        if kind == "text" and show_text:
            print(f"  [{msg['role']} / text] {block['text'][:200]}")
        elif kind == "tool_use":
            print(f"  [assistant / tool_use] {block['name']}({block['input']})   id={block['id']}")
        elif kind == "tool_result":
            flag = "  (ERROR)" if block.get("is_error") else ""
            print(f"  [user / tool_result]  for id={block['tool_use_id']}: {block['content']}{flag}")
        # "thinking" blocks are skipped: on this model their text is empty by default


def show_transcript(history: list) -> None:
    """Print the whole conversation, message by message."""
    print("\n" + "-" * 60 + f"\nCHAT HISTORY ({len(history)} messages)\n" + "-" * 60)
    for i, msg in enumerate(history, 1):
        print(f"#{i}")
        print_message(msg)
    print("-" * 60)


# =====================================================================
# --- 4. The Tool Runner (replaces process_turn) ---
# The SDK handles the "ask -> run tools -> repeat" loop. Instead of calling
# runner.until_done() (which hides the steps), we loop over the runner ourselves:
# each pass gives us Claude's message, and runner.generate_tool_call_response()
# gives us the tool results the runner is about to send back. We record both.
# =====================================================================
def run_agent(history: list, user_message: str, max_iterations: int = 6) -> str:
    """Run the agent for one question and record EVERY message in `history`."""
    # Messages from THIS question only. They're added to `history` at the end,
    # so a failed question leaves the history untouched (same idea as turn_start in SIT).
    new_messages = [{"role": "user", "content": user_message}]

    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        tools=[check_switch_status, check_core_ledger],
        messages=history + new_messages,     # full history -> Claude sees earlier tool calls & results too
        max_iterations=max_iterations,       # safety cap
    )

    final = None
    
    for message in runner:                   # one pass per API call to Claude
        # 1. Record Claude's message. model_dump turns the SDK objects into plain
        #    dicts, so they can be saved as JSON and sent back to the API later.
        #    Thinking blocks are dropped (see "Why thinking blocks are NOT kept" above).
        assistant_msg = {
            "role": "assistant",
            "content": without_thinking(
                [b.model_dump(mode="json", exclude_none=True) for b in message.content]
            ),
        }
        new_messages.append(assistant_msg)
        print_message(assistant_msg, show_text=False)   # live view: tool calls only

        # 2. Record the tool results. This runs the tools (or returns the cached result
        #    if already run) - the runner sends this SAME message back to Claude next.
        #    None means Claude didn't ask for tools, so this was the final answer.
        tool_response = runner.generate_tool_call_response()
        if tool_response:
            new_messages.append(tool_response)
            print_message(tool_response)

        final = message

    # Success: save everything from this question into the shared history and to disk.
    #
    # Why .extend() here but + in `messages=history + new_messages` above?
    # -------------------------------------------------------------------------------------
    # Side-by-Side Summary
    # Operation                            Mutates original?   Result shape
    # history.append(obj)                  Yes                 Adds one object
    # history.append(list_of_objs)         Yes                 Adds a nested list   <- WRONG here
    # history.extend(list_of_objs)         Yes                 Adds each object individually
    # combined = history + list_of_objs    No                  New list, each object individually
    # history += list_of_objs              Yes                 Same as extend
    # -------------------------------------------------------------------------------------
    # Above, `+` gives Claude a combined list WITHOUT touching history (in case the turn fails).
    # Here, the turn succeeded, so .extend() really adds each new message to history.
    history.extend(new_messages)
    save_history(history)

    # ORIGINAL one-line version (kept for reference - does exactly the same as the loop below):
    # return "".join(b.text for b in final.content if b.type == "text")

    # Collect the text of the final answer. final.content can hold several blocks
    # (e.g. thinking + text), so keep only the "text" ones and join them together.
    reply = ""
    for block in final.content:
        if block.type == "text":      # check the block's TYPE, not its text
            reply += block.text       # add it on (no break - there may be more text blocks)
    return reply


# =====================================================================
# --- 5. Interactive CLI Session ---
# =====================================================================
def start_interactive_session():
    history = load_history()   # conversation memory, carried over from earlier runs
    print("=" * 60)
    print("Payment Operations Reconciliation Agent (Tool Runner)")
    print("Enter a transaction reference (e.g., TXN1001, TXN1002, TXN1003)")
    print("or describe a customer issue.")
    print("Commands: 'history' = show full chat, 'clear' = reset, 'exit' = quit.")
    print(f"Loaded {len(history)} messages from {HISTORY_FILE.name}")
    print("=" * 60)

    while True:
        try:
            user_input = input("\nOps User > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting session.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Session closed.")
            break
        if user_input.lower() == "history":
            show_transcript(history)
            continue
        if user_input.lower() == "clear":
            history.clear()
            save_history(history)
            print("Conversation history cleared.")
            continue

        try:
            reply = run_agent(history, user_input)
            print(f"\nAgent > {reply}")
        except Exception as e:
            print(f"\n[Error] {e}")


if __name__ == "__main__":
    start_interactive_session()