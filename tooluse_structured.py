"""
Roadmap step 1 - STRUCTURED OUTPUTS
===================================
Same reconciliation agent as tooluse_SIT.py, but the final answer is no longer
free text. It is JSON that MUST match a fixed schema, so other software
(a database, a dashboard, a ticketing system) can read it safely.

Two layers of protection:
  1. API side   : output_config.format = a JSON Schema. The API constrains Claude's
                  final answer to valid JSON with exactly these fields and values.
  2. Python side: a Pydantic model validates the JSON again before we trust it.
                  (Never trust data crossing a boundary without checking it.)

Plus: `strict: True` on each tool, so tool INPUTS are also guaranteed to match
their schema (e.g. tx_ref is always a string, never missing).

Run:  python tooluse_structured.py
"""
import json                       # turn Python dicts into JSON text (tool results, pretty printing)
import re                         # regular expressions: checks the input looks like "TXN1234"
import sys                        # used below to fix how Windows prints text
from typing import Literal        # Literal["A", "B"] = "this value may ONLY be A or B"

from dotenv import load_dotenv    # reads the .env file so the API key gets into the environment
from pydantic import BaseModel, ValidationError  # BaseModel = typed data class that checks itself
                                                 # ValidationError = what Pydantic raises on bad data
import anthropic                  # the official Claude SDK

# Windows terminals default to cp1252 and crash on some characters (e.g. emojis, "→").
# Forcing UTF-8 means anything Claude writes can be printed safely.
sys.stdout.reconfigure(encoding="utf-8")

# Load ANTHROPIC_API_KEY from .env into the environment. Must run BEFORE the client is created.
load_dotenv()

# The client finds ANTHROPIC_API_KEY by itself, so we never type the key in code.
client = anthropic.Anthropic()

# One constant for the model, so changing models is a one-line change
# (remember how claude-sonnet-4-5 was retired and gave a 404).
MODEL = "claude-sonnet-5-5"


# =====================================================================
# --- 1. Domain Tools (same fake data as tooluse_SIT.py) ---
# These are ordinary Python functions. Claude never runs them; it only ASKS
# us to run them (a tool_use block), and WE run them and send back the result.
# =====================================================================
def check_switch_status(tx_ref: str) -> str:
    # Pretend database of the external payment switch (M-PESA, EthSwitch, MTN MoMo).
    # In a real bank this would be an HTTP call to the switch's API.
    mock_switch = {
        "TXN1001": {"status": "SUCCESS", "amount": 5000, "currency": "KES", "rail": "M-PESA"},
        "TXN1002": {"status": "TIMEOUT", "amount": 12000, "currency": "ETB", "rail": "ETHSWITCH"},
        "TXN1003": {"status": "FAILED", "amount": 250000, "currency": "UGX", "rail": "MTN_MOMO", "reason": "INSUFFICIENT_FUNDS"},
    }
    # .strip() removes spaces, .upper() makes "txn1001" match "TXN1001".
    # .get() returns None (instead of crashing) when the key does not exist.
    record = mock_switch.get(tx_ref.strip().upper())
    if not record:
        # Raising an error here is fine: the agent loop below catches it and
        # tells Claude "is_error: True", so Claude can report NOT_FOUND.
        raise ValueError(f"Transaction reference '{tx_ref}' not found on switch.")
    # Tool results must be text, so turn the dict into a JSON string.
    return json.dumps(record)


def check_core_ledger(tx_ref: str) -> str:
    # Pretend database of the bank's own core banking ledger.
    # posted      = has the money been booked on the customer's account?
    # hold_status = any hold / reversal sitting on the transaction.
    mock_ledger = {
        "TXN1001": {"posted": False, "account": "0110928374", "hold_status": "PENDING_SETTLEMENT"},
        "TXN1002": {"posted": False, "account": "0110928374", "hold_status": "REVERSED"},
        "TXN1003": {"posted": False, "account": "0220481920", "hold_status": "NONE"},
    }
    
    record = mock_ledger.get(tx_ref.strip().upper())   # same clean-up as above
    
    if not record:
        raise ValueError(f"No ledger entry found for '{tx_ref}'.")
    return json.dumps(record)


# The "phone book": maps the tool NAME Claude asks for -> the Python function to run.

# This lets the loop call any tool with one line: TOOL_REGISTRY[name](**input).
TOOL_REGISTRY = {
    "check_switch_status": check_switch_status,
    "check_core_ledger": check_core_ledger,
}

# The shape of the INPUT both tools expect, written as JSON Schema.
# `strict: True` (below) + `additionalProperties: False` = Claude's tool INPUT is
# guaranteed to match this schema exactly. No missing tx_ref, no surprise extra fields.
TX_REF_SCHEMA = {
    "type": "object",                      # the input is a JSON object {...}
    "properties": {
        # the one field: a string. The description helps Claude know what to put in it.
        "tx_ref": {"type": "string", "description": "Unique transaction reference ID, e.g., TXN1001"}
    },
    "required": ["tx_ref"],                # Claude MUST send tx_ref
    "additionalProperties": False,         # ...and NOTHING else (required for strict mode)
}

# The tool "menu" we send to Claude on every request. Claude reads the name and
# description to decide WHEN to use each tool, and the schema to know HOW to call it.
tools = [
    {
        "name": "check_switch_status",     # must match a key in TOOL_REGISTRY
        "description": "Check the real-time status of a transaction on the external payment switch or mobile money rail.",
        "strict": True,                    # API guarantees the input matches input_schema
        "input_schema": TX_REF_SCHEMA,
    },
    {
        "name": "check_core_ledger",
        "description": "Check whether a transaction has been posted or reversed in the core banking ledger.",
        "strict": True,
        "input_schema": TX_REF_SCHEMA,     # same input shape, so we reuse the schema
    },
]


# =====================================================================
# --- 2. The OUTPUT CONTRACT ---
# Written twice on purpose:
#   REPORT_SCHEMA         -> sent to the API, so Claude can only answer in this shape
#   ReconciliationReport  -> Pydantic model, so Python double-checks what came back
# `enum` / Literal limit a field to a fixed list of values, so a dashboard never
# gets "Pending", "pending" and "PENDING" as three different statuses.
# =====================================================================

# The ONLY values allowed for each status field. Anything else is impossible.
SWITCH_STATUSES = ["SUCCESS", "TIMEOUT", "FAILED", "NOT_FOUND"]

LEDGER_STATUSES = ["POSTED", "PENDING_SETTLEMENT", "REVERSED", "NOT_POSTED", "NOT_FOUND"]

ACTIONS = [
    "NONE",                    # systems agree, nothing to fix
    "WAIT_FOR_SETTLEMENT",     # money moved, ledger will catch up
    "QUERY_SWITCH",            # outcome unknown (e.g. timeout) - ask the switch
    "ESCALATE_TO_RECON_TEAM",  # a real break a human must fix
    "CONFIRM_REFERENCE",       # reference not found - check it with the customer
]

# Layer 1: the JSON Schema the API enforces on Claude's FINAL answer.
REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "tx_ref": {"type": "string"},                                      # which transaction
        "switch_status": {"type": "string", "enum": SWITCH_STATUSES},      # one of the list above
        "ledger_status": {"type": "string", "enum": LEDGER_STATUSES},      # one of the list above
        "reconciliation_break": {"type": "boolean"},                       # true / false only
        "recommended_action": {"type": "string", "enum": ACTIONS},         # advice for the human
        "summary": {"type": "string", "description": "One or two plain sentences for the operator."},
    },
    # Every field is required, so the dashboard never gets a half-filled report.
    "required": ["tx_ref", "switch_status", "ledger_status",
                 "reconciliation_break", "recommended_action", "summary"],
    "additionalProperties": False,   # no extra, unexpected fields
}


# Layer 2: the same contract as a Pydantic class. Each line = one field + its type.
# Pydantic checks the types and the Literal values when we call model_validate_json().
class ReconciliationReport(BaseModel):
    tx_ref: str                                                  # must be text
    switch_status: Literal["SUCCESS", "TIMEOUT", "FAILED", "NOT_FOUND"]   # must be one of these
    ledger_status: Literal["POSTED", "PENDING_SETTLEMENT", "REVERSED", "NOT_POSTED", "NOT_FOUND"]
    reconciliation_break: bool                                   # must be True/False
    recommended_action: Literal["NONE", "WAIT_FOR_SETTLEMENT", "QUERY_SWITCH",
                                "ESCALATE_TO_RECON_TEAM", "CONFIRM_REFERENCE"]
    summary: str


# The system prompt = the agent's job description. The schema controls the SHAPE
# of the answer; this prompt controls the MEANING (what counts as a break, etc.).
SYSTEM_PROMPT = (
    "You are a Tier-2 Payment Operations reconciliation engine. "            # role
    "For the given transaction reference, ALWAYS check both the switch and the core ledger, "  # process
    "then report. State facts ONLY from tool results; if a tool says not found, use NOT_FOUND. "  # grounding
    "A reconciliation_break is true only when the two systems disagree about whether money moved. "  # business rule
    "You cannot post, reverse or refund - recommended_action is advice for a human. "  # limits
    # HUMAN TOUCH: the schema fixes the SHAPE, but the summary's TONE is still ours to set.
    "Write the summary like a helpful, calm colleague talking to the operator: plain words, "
    "no jargon, and say clearly what (if anything) they should do next."  # tone
)


# =====================================================================
# --- 3. Agent loop (same shape as process_turn in tooluse_SIT.py) ---
# Only differences: output_config on the request, and validation at the end.
# Returns a ReconciliationReport OBJECT, not a string.
# =====================================================================
def reconcile(tx_ref: str, max_turns: int = 6) -> ReconciliationReport:
    # A fresh conversation for every reference: each report stands alone,
    # so there is no chat history to carry between transactions.
    messages = [{"role": "user", "content": f"Reconcile transaction {tx_ref}."}]

    # Safety cap: at most `max_turns` API calls, so a confused model can't loop forever
    # (and burn money). range(1, 7) gives 1, 2, 3, 4, 5, 6.
    for turn in range(1, max_turns + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=2048,          # upper limit on the reply length (room for thinking + JSON)
            system=SYSTEM_PROMPT,     # the job description, sent every time (the API is stateless)
            tools=tools,              # the tool menu, also sent every time
            messages=messages,        # the WHOLE conversation so far
            # NEW: the final answer must be JSON matching REPORT_SCHEMA.
            # Tool calls still happen normally; only the FINAL text is constrained.
            output_config={"format": {"type": "json_schema", "schema": REPORT_SCHEMA}},
        )
        # Save Claude's reply (ALL blocks: text, thinking, tool_use) into the history.
        # The next request needs it, because tool_result must answer a tool_use it can see.
        messages.append({"role": "assistant", "content": response.content})

        # --- Path A: Claude wants tools run ---
        if response.stop_reason == "tool_use":
            tool_results = []                          # collect ALL results for this turn
            for block in response.content:            # a reply can contain several blocks
                if block.type == "tool_use":           # only act on tool requests (skip text/thinking)
                    print(f"  [tool] {block.name}({block.input})")   # show the user what's happening
                    try:
                        # Look up the function by name and pass the input dict as keyword args:
                        # {"tx_ref": "TXN1001"}  ->  check_switch_status(tx_ref="TXN1001")
                        output = TOOL_REGISTRY[block.name](**block.input)
                        # tool_use_id links this result to the exact request Claude made.
                        tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
                    except Exception as exc:
                        # Don't crash: send the error BACK to Claude with is_error=True.
                        # Claude can then react (e.g. report NOT_FOUND) instead of us dying.
                        tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                             "content": f"Error: {exc}", "is_error": True})
            # All results go back together in ONE user message (an API rule).
            messages.append({"role": "user", "content": tool_results})
            continue                                   # go round again: next API call

        # --- Path B: Claude has finished ---
        # Check WHY it stopped before trusting the output. A cut-off (max_tokens)
        # or refused answer is not a valid report, even if it looks like JSON.
        if response.stop_reason != "end_turn":
            raise RuntimeError(f"No valid report: stop_reason = {response.stop_reason}")

        # Join all the text blocks into one string (thinking blocks are skipped).
        # Because of output_config, this text IS the JSON report.
        text = "".join(b.text for b in response.content if b.type == "text")
        # Layer 2: validate in Python. model_validate_json parses the JSON AND checks
        # every field and allowed value. Bad data raises ValidationError right here,
        # instead of corrupting a database later.
        return ReconciliationReport.model_validate_json(text)

    # We only get here if all turns were used up without a final answer.
    raise RuntimeError("Agent exceeded maximum allowed tool iterations.")


# =====================================================================
# --- 4. HUMAN TOUCH: turning the report into something a person enjoys reading ---
# The JSON is for MACHINES (databases, dashboards). A person at a terminal deserves
# plain words. Because the report is a typed object with FIXED values (enum/Literal),
# we can safely map each value to a friendly phrase with a simple dictionary.
# =====================================================================

# Each machine value -> (icon, plain-English meaning). Keys match the enums above exactly.
SWITCH_WORDS = {
    "SUCCESS":   ("✅", "the payment went through"),
    "TIMEOUT":   ("⏳", "no final answer yet (it timed out)"),
    "FAILED":    ("❌", "the payment failed"),
    "NOT_FOUND": ("❓", "we couldn't find it"),
}
LEDGER_WORDS = {
    "POSTED":             ("✅", "booked on the customer's account"),
    "PENDING_SETTLEMENT": ("⏳", "waiting to settle"),
    "REVERSED":           ("↩️", "reversed"),
    "NOT_POSTED":         ("➖", "not booked"),
    "NOT_FOUND":          ("❓", "we couldn't find it"),
}
ACTION_WORDS = {
    "NONE":                   "Nothing to do - all good here. 🙂",
    "WAIT_FOR_SETTLEMENT":    "Give it a little time - the ledger should catch up on its own.",
    "QUERY_SWITCH":           "Please check with the switch to confirm the final outcome.",
    "ESCALATE_TO_RECON_TEAM": "Please pass this to the reconciliation team - it needs a human fix.",
    "CONFIRM_REFERENCE":      "Could you double-check the reference with the customer?",
}

# What a real reference looks like: "TXN" + exactly 4 digits (any case, e.g. txn1003).
REF_PATTERN = re.compile(r"^TXN\d{4}$", re.IGNORECASE)


def print_report(report: ReconciliationReport) -> None:
    """Print the validated report as a friendly card instead of raw JSON."""
    s_icon, s_text = SWITCH_WORDS[report.switch_status]    # safe: value is guaranteed valid
    l_icon, l_text = LEDGER_WORDS[report.ledger_status]

    print(f"\n  📄 Here's what I found for {report.tx_ref}:")
    print(f"     {s_icon} Switch : {s_text}")
    print(f"     {l_icon} Ledger : {l_text}")

    # The headline changes with the most important field: is there a break?
    if report.reconciliation_break:
        print("     ⚠️  Heads up: the two systems DISAGREE about this payment.")
    else:
        print("     🤝 Good news: both systems agree.")

    print(f"\n  💬 {report.summary}")                        # Claude's own friendly words
    print(f"  👉 Next step: {ACTION_WORDS[report.recommended_action]}")

    # Still show the machine view, but small and last - it's what a system would store.
    # print(json.dumps(report.model_dump(), indent=2))     # old: big JSON block
    print(f"\n  (for systems) {report.model_dump_json()}")


# =====================================================================
# --- 5. CLI ---
# The little command-line app: type a reference, get a validated report.
# `if __name__ == "__main__"` = only run this when the file is run directly,
# not when another file imports reconcile() from it.
# =====================================================================
if __name__ == "__main__":
    # print("Structured Reconciliation Agent - type a reference (TXN1001/2/3), or 'exit'.")
    print("👋 Hi! I'm your reconciliation assistant.")
    print("   Give me a transaction reference (e.g. TXN1001, TXN1002, TXN1003)")
    print("   and I'll check the switch and the ledger for you. Type 'exit' to leave.")
    while True:                                        # keep asking until the user quits
        try:
            ref = input("\nTX ref > ").strip()         # read a line, remove spaces at both ends
        except (KeyboardInterrupt, EOFError):          # Ctrl+C / Ctrl+Z ends the program cleanly
            break
        if not ref:                                    # empty input: ask again (no wasted API call)
            continue
        if ref.lower() in {"exit", "quit"}:            # quit commands, any letter case
            break

        # HUMAN TOUCH + saves money: "hello" is not a reference, so answer kindly
        # ourselves instead of paying for two tool calls that can only say NOT_FOUND.
        if not REF_PATTERN.match(ref):
            print(f"  🙂 Hmm, '{ref}' doesn't look like a transaction reference.")
            print("     They look like TXN followed by 4 digits, e.g. TXN1003. Want to try again?")
            continue

        ref = ref.upper()   # "txn1001" -> "TXN1001", so the report always shows the standard form

        print("  🔎 Let me check that for you...")
        try:
            report = reconcile(ref)                    # run the agent -> a ReconciliationReport
        except (ValidationError, RuntimeError, anthropic.APIError) as e:
            # ValidationError = JSON did not match the contract
            # RuntimeError    = bad stop_reason, or too many turns
            # APIError        = network / auth / credit problems
            print(f"  😕 Sorry, something went wrong on my side: {e}")
            print("     Please try again in a moment.")
            continue

        # The report is a typed Python object, so we can turn it into a friendly card.
        print_report(report)

    print("\n👋 Bye! Thanks for keeping the books balanced.")
