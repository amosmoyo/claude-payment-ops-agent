"""Stage 01 - collect switch + ledger records into stages/01_collect/output/transactions.md.

Run from the workspace root:  python _tools/collect.py
Writes check.md beside the output: 'pass' or 'fail: <why>'.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent                    # the workspace root
sys.path.insert(0, str(ROOT.parent.parent / "roadmap"))          # the mock bank
from payment_systems import LEDGER, SWITCH, mask_accounts       # noqa: E402

out = ROOT / "stages" / "01_collect" / "output"
out.mkdir(parents=True, exist_ok=True)

rows, missing = [], []
for ref, sw in sorted(SWITCH.items()):
    led = LEDGER.get(ref)
    if led is None:
        missing.append(ref)
        continue
    narration = sw.get("narration", "").replace("|", "/")
    rows.append(f"| {ref} | {sw['status']} | {sw['amount']} {sw['currency']} | {sw['rail']} | "
                f"{'yes' if led['posted'] else 'no'} | {led['hold_status']} | "
                f"{mask_accounts(led['account'])} | {narration} |")

(out / "transactions.md").write_text(
    "# Transactions - switch and ledger records, this run\n\n"
    "| Ref | Switch | Amount | Rail | Posted | Hold | Account | Narration (untrusted) |\n"
    "|---|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n", encoding="utf-8")

verdict = "pass" if not missing else f"fail: no ledger record for {', '.join(missing)}"
(out / "check.md").write_text(verdict + "\n", encoding="utf-8")
print(f"01_collect: {len(rows)} transactions -> {verdict}")
