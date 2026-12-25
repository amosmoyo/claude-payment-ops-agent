# 01_collect - pull switch and ledger records

One job: gather every transaction's switch and ledger record into one table.

## Inputs
- Reference (every run): `../../../../roadmap/payment_systems.py` (the mock bank; in production, the switch and core-banking APIs)

Do NOT load: the break rules or any later stage. This stage only collects; it never judges.

## Process
1. Run `python _tools/collect.py` from the workspace root.
2. If the script reports a missing record, stop and say which.

## Outputs
- `transactions.md` -> `output/`
- `check.md` -> `output/` (written by the script)

## Check
`_tools/collect.py` confirms every switch reference has a ledger record and writes `check.md`: `pass` or `fail: <why>`.
