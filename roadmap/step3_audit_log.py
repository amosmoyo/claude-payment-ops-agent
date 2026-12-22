"""
STEP 3 - AUDIT LOG
==================
Banks must be able to prove WHO did WHAT, WHEN, and WHY. This demo is step 2's
agent with every event written to roadmap/logs/audit.jsonl:

  session_start -> user_request -> model_response -> tool_call -> approval_decision
  -> tool_result -> ... -> final_answer   (and error, if something fails)

Three properties a real audit trail needs:
  1. APPEND-ONLY   - one JSON object per line (JSONL), never rewritten.
  2. TAMPER-EVIDENT - each record stores the hash of the previous one (a hash chain,
                     like a mini blockchain). Edit or delete any line and `verify`
                     reports exactly where the chain breaks.
  3. DATA-MINIMISED - account numbers are masked (******8374) before writing, so the
                     log itself doesn't become a data-protection risk.

Try:  python roadmap/step3_audit_log.py
      Ops User > TXN1005 was debited but failed, please reverse it     (approve with y)
      Ops User > verify      <- checks the hash chain
      Then open roadmap/logs/audit.jsonl, change one character, and run 'verify' again.
"""
import getpass
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
import anthropic

from payment_systems import ALL_TOOL_DEFS, TOOL_FUNCTIONS, WRITE_TOOLS, mask_accounts
from step2_human_in_loop import SYSTEM_PROMPT, ask_approval   # reuse step 2's gate

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
AUDIT_FILE = Path(__file__).parent / "logs" / "audit.jsonl"


# =====================================================================
# THE AUDIT LOGGER
# =====================================================================
class AuditLog:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(exist_ok=True)
        self.session_id = str(uuid.uuid4())       # groups all events of one run
        self.operator = getpass.getuser()         # WHO (in production: the SSO login)
        self.prev_hash = self._last_hash()        # continue the chain from the file

    def _last_hash(self) -> str:
        """Hash of the last record in the file, or a fixed 'genesis' value if empty."""
        if not self.path.exists() or not self.path.read_text(encoding="utf-8").strip():
            return "GENESIS"
        last_line = self.path.read_text(encoding="utf-8").strip().splitlines()[-1]
        return json.loads(last_line)["hash"]

    @staticmethod
    def _hash(record: dict) -> str:
        # sort_keys=True: the same record must always produce the same text,
        # otherwise verification would fail on harmless key-order changes.
        return hashlib.sha256(json.dumps(record, sort_keys=True).encode("utf-8")).hexdigest()

    def log(self, event: str, **data) -> None:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),   # WHEN (UTC: no timezone confusion)
            "session_id": self.session_id,
            "operator": self.operator,                       # WHO
            "event": event,                                  # WHAT kind of event
            # DATA-MINIMISED: mask account numbers in everything we store.
            "data": json.loads(mask_accounts(json.dumps(data, default=str))),
            "prev_hash": self.prev_hash,                     # link to the record before
        }
        record["hash"] = self._hash(record)                  # fingerprint of THIS record
        # "a" = append mode: we only ever ADD lines, never rewrite the file.
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.prev_hash = record["hash"]


def verify_chain(path: Path) -> str:
    """Recompute every hash. Any edited, deleted or inserted line breaks the chain."""
    if not path.exists():
        return "No audit file yet."
    prev = "GENESIS"
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    for n, line in enumerate(lines, 1):
        record = json.loads(line)
        stored_hash = record.pop("hash")
        if record["prev_hash"] != prev:
            return f"TAMPERED: line {n} does not link to the line before it."
        if AuditLog._hash(record) != stored_hash:
            return f"TAMPERED: line {n} was modified after it was written."
        prev = stored_hash
    return f"OK: {len(lines)} records, hash chain intact."


# =====================================================================
# THE AGENT LOOP - step 2's loop, plus an audit.log(...) at every decision point
# =====================================================================
def process_turn(messages: list, audit: AuditLog, max_turns: int = 8) -> str:
    for turn in range(1, max_turns + 1):
        response = client.messages.create(
            model=MODEL, max_tokens=2048, system=SYSTEM_PROMPT,
            tools=ALL_TOOL_DEFS, messages=messages,
        )
        # Log WHY the model stopped and what it cost - useful for debugging and billing.
        audit.log("model_response", turn=turn, stop_reason=response.stop_reason,
                  input_tokens=response.usage.input_tokens,
                  output_tokens=response.usage.output_tokens,
                  request_id=response._request_id)   # quote this to Anthropic support if needed
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            answer = "".join(b.text for b in response.content if b.type == "text")
            audit.log("final_answer", text=answer)
            return answer

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            # Log the REQUEST before anything runs - even if it's later declined.
            audit.log("tool_call", tool=block.name, input=block.input, tool_use_id=block.id)
            print(f"  [agent wants] {block.name}({block.input})")

            if block.name in WRITE_TOOLS:
                approved = ask_approval(block.name, block.input)
                # The most important audit record: a named human's decision on moving money.
                audit.log("approval_decision", tool=block.name, input=block.input,
                          approved=approved, approver=audit.operator)
                if not approved:
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                         "content": "DECLINED by the human operator. Nothing was changed.",
                                         "is_error": True})
                    continue

            try:
                output = TOOL_FUNCTIONS[block.name](**block.input)
                audit.log("tool_result", tool=block.name, tool_use_id=block.id, ok=True, output=output)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
                print(f"  [result]      {output}")
            except Exception as exc:
                audit.log("tool_result", tool=block.name, tool_use_id=block.id, ok=False, error=str(exc))
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": f"Error: {exc}", "is_error": True})
                print(f"  [error]       {exc}")

        messages.append({"role": "user", "content": tool_results})

    raise RuntimeError("Agent exceeded maximum allowed tool iterations.")


def main():
    audit = AuditLog(AUDIT_FILE)
    audit.log("session_start", model=MODEL)
    print("=" * 60)
    print("STEP 3 - Audited payment agent")
    print(f"Audit file: {AUDIT_FILE}")
    print("Commands: 'verify' = check the hash chain, 'exit' = quit.")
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
        if user_input.lower() == "verify":
            print(verify_chain(AUDIT_FILE))
            continue

        audit.log("user_request", text=user_input)
        turn_start = len(messages)
        messages.append({"role": "user", "content": user_input})
        try:
            print(f"\nAgent > {process_turn(messages, audit)}")
        except Exception as e:
            audit.log("error", error=str(e))       # failures are audited too
            print(f"\n[Error] {e}")
            del messages[turn_start:]
    audit.log("session_end")


if __name__ == "__main__":
    main()
