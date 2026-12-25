# 02_reconcile - classify each transaction by rule

One job: apply the break rules to every transaction.

## Inputs
- Working (this run): `../01_collect/output/transactions.md`
- Reference (every run): `../../_shared/break-rules.md`

Do NOT load: the report format, earlier runs, the raw mock bank file.

## Process
1. If `../01_collect/output/check.md` does not start with `pass`, stop.
2. Run `python _tools/reconcile.py` from the workspace root.

## Outputs
- `breaks.md` -> `output/`
- `check.md` -> `output/` (written by the script)

## Check
`_tools/reconcile.py` confirms every transaction got exactly one classification and writes `check.md`.
