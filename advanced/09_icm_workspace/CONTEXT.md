# Weekly Break Report - the pipeline

The flow in one line: collect the records, apply the break rules, write the report a manager signs.

| Stage | Job | Done by |
|---|---|---|
| `01_collect` | pull switch and ledger records | script |
| `02_reconcile` | classify each transaction by rule | script |
| `03_report` | write the manager's report | agent, then a person signs off |

Each stage's own `CONTEXT.md` holds its inputs, outputs and check.

Factory (stable, every run): `_shared/break-rules.md`
Product (new each run): each stage's `output/`

Status is whatever exists: a stage is complete when its `output/` holds an artifact and any `check.md` there says pass.

Why stages 01 and 02 are scripts: they are exact and repeatable, so they "hardened" into code. Only stage 03 needs judgment and writing, so only stage 03 uses a model.
