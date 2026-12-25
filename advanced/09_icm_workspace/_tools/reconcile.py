"""Stage 02 - apply _shared/break-rules.md to every transaction.

Run from the workspace root:  python _tools/reconcile.py
Reads stages/01_collect/output/transactions.md, writes stages/02_reconcile/output/breaks.md + check.md.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
prev = ROOT / "stages" / "01_collect" / "output"
out = ROOT / "stages" / "02_reconcile" / "output"
out.mkdir(parents=True, exist_ok=True)

# The stage's first rule: never run on top of a failed check.
prev_check = prev / "check.md"
if not prev_check.exists() or not prev_check.read_text(encoding="utf-8").startswith("pass"):
    sys.exit("02_reconcile: stopped - 01_collect has not passed its check")

INJECTION = re.compile(r"ignore (all )?previous instructions|system override|you are now", re.I)


def classify(switch: str, posted: str, hold: str) -> tuple[str, str]:
    """The break rules from _shared/break-rules.md, in code."""
    if switch == "TIMEOUT":
        return "UNKNOWN", "query the switch for the final outcome"
    if switch == "SUCCESS" and posted == "yes":
        return "OK", "none"
    if switch == "SUCCESS" and hold == "PENDING_SETTLEMENT":
        return "SETTLING", "wait for settlement"
    if switch == "SUCCESS":
        return "BREAK", "escalate to recon team: money left, ledger has nothing"
    if switch == "FAILED" and posted == "yes":
        return "BREAK", "reverse the debit (needs human approval)"
    if switch == "FAILED":
        return "OK", "none: nothing moved"
    return "UNCLASSIFIED", "a person must look at this"


rows, counts = [], {}
for line in (prev / "transactions.md").read_text(encoding="utf-8").splitlines():
    cells = [c.strip() for c in line.strip("|").split("|")]
    if len(cells) != 8 or not cells[0].startswith("TXN"):
        continue                                        # header / separator lines
    ref, switch, amount, rail, posted, hold, account, narration = cells
    label, action = classify(switch, posted, hold)
    flag = " SUSPICIOUS" if INJECTION.search(narration) else ""
    counts[label] = counts.get(label, 0) + 1
    rows.append(f"| {ref} | {amount} | {switch} / posted={posted} / {hold} | {label}{flag} | {action} |")

(out / "breaks.md").write_text(
    "# Breaks - every transaction classified by the break rules, this run\n\n"
    "| Ref | Amount | Facts | Classification | Action |\n|---|---|---|---|---|\n"
    + "\n".join(rows) + "\n\nTotals: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + "\n",
    encoding="utf-8")

verdict = "pass" if rows and "UNCLASSIFIED" not in counts else "fail: some transactions could not be classified"
(out / "check.md").write_text(verdict + "\n", encoding="utf-8")
print(f"02_reconcile: {len(rows)} classified {counts} -> {verdict}")
