"""
Payment Operations Reconciliation Agent
=======================================
An AI agent that investigates "my payment didn't arrive" complaints by checking
two systems and comparing them:
  1. The payment SWITCH  (did the money actually move on M-Pesa / EthSwitch / MoMo?)
  2. The core LEDGER     (did the bank record it in the customer's account?)
If they disagree, there is a reconciliation break that someone must fix.
"""
import json        # tool results must be TEXT; json.dumps turns our dicts into clean text Claude can read
import sys         # used once below, to fix how Windows prints special characters
from dotenv import load_dotenv   # reads the .env file so the API key never appears in the code
import anthropic   # the official Claude SDK: handles HTTP, auth, retries and response parsing for us

# Windows terminals default to an old encoding (cp1252) that crashes on characters
# like "→" or "≈" that Claude often uses. UTF-8 can print anything.
sys.stdout.reconfigure(encoding="utf-8")

# Loads ANTHROPIC_API_KEY from .env into the environment. Must run BEFORE creating the client.
load_dotenv()

# One client for the whole program. It finds ANTHROPIC_API_KEY by itself.
client = anthropic.Anthropic()

# Kept in one constant so switching models is a one-line change.
# (claude-sonnet-4-5 was retired on 2026-11-30, which is why this was updated.)
MODEL = "claude-sonnet-5-5"


# =====================================================================
# --- 1. Domain Tools (Simulated Fintech APIs) ---
# These are ordinary Python functions. Claude NEVER runs them itself:
# it asks us to, and process_turn() below runs them and sends back the results.
# In production these would call the real switch / core banking APIs.
# =====================================================================
def check_switch_status(tx_ref: str) -> str:
    """Simulates querying an Instant Payment Switch / M-Pesa status API."""
    # Fake switch data. Each transaction is a different test scenario:
    #   TXN1001 = money moved      (but see the ledger: not posted -> a BREAK)
    #   TXN1002 = outcome unknown  (timeout)
    #   TXN1003 = rejected         (has an extra "reason" field explaining why)
    mock_switch = {
        "TXN1001": {"status": "SUCCESS", "amount": 5000, "currency": "KES", "rail": "M-PESA"},
        "TXN1002": {"status": "TIMEOUT", "amount": 12000, "currency": "ETB", "rail": "ETHSWITCH"},
        "TXN1003": {"status": "FAILED", "amount": 250000, "currency": "UGX", "rail": "MTN_MOMO", "reason": "INSUFFICIENT_FUNDS"},
    }
    # .strip().upper() makes the tool forgiving: " txn1001 " still matches "TXN1001".
    # .get() returns None for unknown refs instead of crashing like mock_switch[...] would.
    record = mock_switch.get(tx_ref.strip().upper())
    if not record:
        # Raising (not returning) an error lets process_turn() catch it and send it
        # back to Claude marked is_error=True, so Claude knows the lookup FAILED.
        raise ValueError(f"Transaction reference '{tx_ref}' not found on switch.")
    # Tool results sent to Claude must be text, and JSON is clear and structured.
    return json.dumps(record)


def check_core_ledger(tx_ref: str) -> str:
    """Simulates querying T24 / BR.Net core banking ledger postings."""
    # Fake ledger data, matched to the switch data above:
    #   TXN1001 = not posted, still held  -> disagrees with switch SUCCESS (needs action)
    #   TXN1002 = hold reversed           -> customer got money back after the timeout
    #   TXN1003 = no hold                 -> agrees with switch FAILED (nothing to fix)
    # Account numbers are strings so the leading "0" is not lost.
    mock_ledger = {
        "TXN1001": {"posted": False, "account": "0110928374", "hold_status": "PENDING_SETTLEMENT"},
        "TXN1002": {"posted": False, "account": "0110928374", "hold_status": "REVERSED"},
        "TXN1003": {"posted": False, "account": "0220481920", "hold_status": "NONE"},
    }
    # Same forgiving lookup and error pattern as check_switch_status.
    record = mock_ledger.get(tx_ref.strip().upper())
    if not record:
        raise ValueError(f"No ledger entry found for '{tx_ref}'.")
    return json.dumps(record)


# =====================================================================
# --- 2. Tool Registry & Schemas ---
# Each tool needs TWO things:
#   - TOOL_REGISTRY : for OUR code  -> maps the name Claude uses to the real function
#   - tools         : for CLAUDE    -> describes what each tool does and what input it needs
# The "name" in both MUST match exactly, or the registry lookup fails.
# =====================================================================
TOOL_REGISTRY = {
    "check_switch_status": check_switch_status,   # the function object itself (no brackets, so not called yet)
    "check_core_ledger": check_core_ledger,
}

tools = [
    {
        "name": "check_switch_status",
        # Claude decides WHEN to use a tool based only on this description,
        # so it says clearly what the tool checks.
        "description": "Check the real-time status of a transaction on the external payment switch or mobile money rail.",
        # input_schema (JSON Schema) tells Claude exactly what arguments to send.
        # The SDK passes them on as block.input, e.g. {"tx_ref": "TXN1001"}.
        "input_schema": {
            "type": "object",
            "properties": {
                # The example ("e.g., TXN1001") shows Claude the expected format.
                "tx_ref": {"type": "string", "description": "Unique transaction reference ID, e.g., TXN1001"}
            },
            "required": ["tx_ref"],   # Claude must always send tx_ref; the call is useless without it
        },
    },
    {
        "name": "check_core_ledger",
        # The wording "posted or reversed" separates this tool from the switch tool,
        # so Claude knows the two answer different questions.
        "description": "Check whether a transaction has been posted or reversed in the core banking ledger.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tx_ref": {"type": "string", "description": "Unique transaction reference ID, e.g., TXN1001"}
            },
            "required": ["tx_ref"],
        },
    },
]

# The system prompt sets Claude's ROLE and RULES for the whole conversation.
# "always cross-check both" makes Claude call BOTH tools, even when the user names only
# one system. Neither tool alone can show a reconciliation break.
# The last sentence covers vague questions: ask for a reference instead of guessing.
SYSTEM_PROMPT = (
    "You are a Tier-2 Payment Operations Assistant. "
    "If the user provides a transaction reference (or asks about a transaction), "
    "always cross-check both the external switch status and the core banking ledger "
    "before recommending reconciliation actions. "
    "If the user has not provided a reference yet, politely ask for the transaction reference ID "
    "or customer details so you can investigate."
)


# =====================================================================
# --- 3. Multi-Turn Tool Loop (Mutates shared conversation history) ---
# THIS IS THE AGENT. One user question can need several calls to Claude:
#     ask Claude -> Claude asks for tools -> we run them -> send results -> ask again ...
# ... until Claude stops asking for tools and gives a final answer.
#
# "Mutates shared history": this function APPENDS to the same `messages` list
# that start_interactive_session() owns. That's how the conversation remembers
# earlier transactions on the next question.
#
# TWO LOOPS - don't mix them up:
#   start_interactive_session  -> one pass per QUESTION you type        (outer loop)
#      └── process_turn        -> one pass per API CALL to Claude       (inner loop)
#   The `turn` variable below counts API calls for ONE question, not questions.
#
# THE TWO PATHS THROUGH THIS FUNCTION (seen in a real run):
#   Question 1 - short path (no reference given, nothing to look up):
#       API call 1 -> stop_reason "end_turn" -> return text immediately (e.g. asks for a tx ref)
#   Question 2 - agent path (reference given):
#       API call 1 -> stop_reason "tool_use" -> run check_switch_status + check_core_ledger
#                  -> append BOTH results in ONE user message -> loop again
#       API call 2 -> stop_reason "end_turn" -> return the final answer
#
# KEY TAKEAWAY: our code never decides whether to use tools - CLAUDE does, based on
# the question and the system prompt. Our code only follows stop_reason.
# The model decides and the code executes. That split is what makes this an agent.
# =====================================================================
def process_turn(messages: list, max_turns: int = 6) -> str:
    # A for-loop with a limit instead of `while True`. If Claude keeps calling tools
    # (a confused model, or a tool that keeps failing), we stop after 6 rounds
    # instead of looping forever and spending money.
    for turn in range(1, max_turns + 1):

        # Send the WHOLE conversation so far. The API has no memory between calls,
        # so Claude only knows what is in `messages` right now.
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,          # caps the length of each reply, so cost stays bounded
            system=SYSTEM_PROMPT,     # resent every call, so the rules apply to every step
            tools=tools,              # resent every call, so Claude knows which tools exist each time
            messages=messages,
        )

        # Save Claude's reply to the history BEFORE doing anything else.
        # We append the full response.content (every block), not just the text, because
        # it contains the tool_use blocks. The tool_result blocks we send next must match
        # a tool_use in the previous assistant message, or the API returns a 400 error.
        messages.append({"role": "assistant", "content": response.content})

        # The exit door: stop_reason tells us WHY Claude stopped.
        #   "tool_use" -> Claude wants tools run, so keep looping
        #   anything else (usually "end_turn") -> Claude is done, return its answer
        #
        # stop_reason vs block.type: related but NOT the same thing.
        #   response.stop_reason -> ONE string for the WHOLE response: why generation stopped.
        #                           Values: "end_turn", "tool_use", "max_tokens",
        #                           "stop_sequence", "pause_turn", "refusal".
        #   block.type           -> one string PER BLOCK in response.content: what that item is.
        #                           Values: "text", "tool_use", "thinking", ...
        # EXAMPLE - a tool-calling response looks roughly like this:
        #
        #   response.stop_reason = "tool_use"
        #
        #   response.content = [
        #       {"type": "text", "text": "Let me check that for you."},
        #       {"type": "tool_use", "id": "toolu_123", "name": "check_switch_status", "input": {"tx_ref": "TXN1003"}}
        #   ]
        #
        # Analogy: stop_reason is the email SUBJECT LINE ("Action Required").
        #          block.type is EACH LINE of the body (which part is the action).
        #
        # This line is the GATEKEEPER: it decides whether to take the tool path at all.
        if response.stop_reason != "tool_use":
            # response.content is a LIST of blocks (text, tool_use, thinking...).
            # Keep only the text blocks and join them into one string.
            return "".join(b.text for b in response.content if b.type == "text")

        # Collect ALL results for this round in one list. Claude can ask for several
        # tools at once (here usually both switch AND ledger). All the answers must go
        # back together in ONE user message.
        tool_results = []

        # Walk through every block Claude sent; some are text, some are tool requests.
        for block in response.content:

            # This line is the SELECTOR: stop_reason told us "there are tool requests",
            # block.type tells us WHICH blocks they are. Text/thinking blocks are skipped.
            # Only tool_use blocks are requests to run something.
            if block.type == "tool_use":
                # Look up the real function by the name Claude used.
                # .get() returns None (not a crash) if Claude names a tool we don't have.
                func = TOOL_REGISTRY.get(block.name)

                # Show the human operator what the agent is doing.
                # In ops/fintech work, every action should be visible and auditable.
                print(f"  [System] Checking loop {block.name}({block.input})...")

                # try/except so ONE failing tool doesn't crash the whole agent.
                # Errors become messages Claude can read and react to.
                try:
                    # Unknown tool name -> raise, so the except below reports it to Claude.
                    if not func:
                        raise KeyError(f"Unknown tool: {block.name}")

                    # Run the real function. ** unpacks the dict Claude sent:
                    #   block.input = {"tx_ref": "TXN1001"}
                    #   func(**block.input)  is the same as  func(tx_ref="TXN1001")
                    output = func(**block.input)

                    # Package the success result for Claude.
                    tool_results.append({
                        "type": "tool_result",
                        # tool_use_id links this result to the request that asked for it.
                        # With two tools called at once, it tells Claude which answer is which.
                        "tool_use_id": block.id,
                        "content": output,
                    })

                except Exception as exc:
                    # Log the error for the operator...
                    print(f"  [System] Tool error: {exc}")

                    # ...and STILL send a result to Claude. Every tool_use MUST get a
                    # tool_result, or the next API call fails. is_error=True tells Claude
                    # the call failed, so it can explain the problem or ask the user for a
                    # corrected reference, instead of treating the error text as data.
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error executing tool: {exc}",
                        "is_error": True,
                    })

        # Tool results go back as a "user" message (the API's rule: the user side
        # supplies tool outputs). Then the loop repeats and Claude reads the results.
        messages.append({"role": "user", "content": tool_results})

    # Only reached if all 6 rounds were used without a final answer.
    # Raising (instead of returning half an answer) lets the caller clean up history.
    raise RuntimeError("Agent exceeded maximum allowed tool iterations.")


# =====================================================================
# --- 4. Interactive CLI Session ---
# The outer loop: one pass per question the operator types.
# process_turn() = the inner loop (may call Claude several times per question).
# =====================================================================
def start_interactive_session():
    # The conversation memory for this session. It lives here and is passed into
    # process_turn(), so follow-ups like "and what about the other one?" work.
    messages = []

    # Banner: tells the operator what the tool is and how to use it.
    print("=" * 60)
    print("Payment Operations Reconciliation Agent")
    print("Enter a transaction reference (e.g., TXN1001, TXN1002, TXN1003)")
    print("or describe a customer issue. Type 'exit' to quit or 'clear' to reset.")
    print("=" * 60)

    while True:
        try:
            # .strip() removes accidental spaces, so " exit " still works.
            user_input = input("\nOps User > ").strip()
        except (KeyboardInterrupt, EOFError):
            # Ctrl+C (KeyboardInterrupt) or end of input (EOFError, e.g. piped input)
            # exits cleanly instead of printing a long traceback.
            print("\nExiting session.")
            break

        # Empty input -> ask again. Sending "" to the API causes a 400 error.
        if not user_input:
            continue
        # A set {} is used for fast membership checks; accepts both words.
        if user_input.lower() in {"exit", "quit"}:
            print("Session closed.")
            break
        # Start a fresh investigation without restarting the program. This also stops
        # the history (and the token cost) from growing forever.
        if user_input.lower() == "clear":
            messages.clear()
            print("Conversation history cleared.")
            continue

        # Remember where this turn starts, so we can undo ALL of it on failure
        turn_start = len(messages)

        # Append user input to persistent history
        messages.append({"role": "user", "content": user_input})

        try:
            # Hand the question to the agent loop. It may call Claude and the tools
            # several times before returning the final text.
            reply = process_turn(messages)
            print(f"\nAgent > {reply}")
        except Exception as e:
            # Any failure (network, API error, max turns exceeded) is reported without
            # crashing the session, so the operator can keep working.
            print(f"\n[Error] {e}")
            # Remove everything this turn added (user message, tool calls, tool results).
            # A half-finished turn left in history (e.g. a tool_use with no tool_result)
            # would make EVERY later API call fail.
            del messages[turn_start:]


# Runs the session only when this file is executed directly (python tooluse_SIT.py).
# If another file does `import tooluse_SIT` to reuse the tools, nothing starts by itself.
if __name__ == "__main__":
    start_interactive_session()
