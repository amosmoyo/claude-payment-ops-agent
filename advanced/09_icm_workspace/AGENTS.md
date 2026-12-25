# Weekly Break Report

A pipeline that turns switch and ledger records into a weekly reconciliation break report for the payment operations manager.

## Where things live

| Folder | What it holds |
|---|---|
| `stages/` | the pipeline, in execution order |
| `_shared/` | factory: the break rules, the same every run |
| `_tools/` | scripts the stages call; `links.py` checks every link and input path |

## Route by what just happened

| If | Go to | Then stop at |
|---|---|---|
| starting a new run | [01_collect](stages/01_collect/CONTEXT.md) | the stage's check |
| 01_collect passed its check | [02_reconcile](stages/02_reconcile/CONTEXT.md) | the stage's check |
| 02_reconcile passed its check | [03_report](stages/03_report/CONTEXT.md) | the person's sign-off |
| asked for status | scan `stages/*/output/` and any `check.md` | report what exists |

## The one rule

Nothing moves to the next stage until the last one's check passes.

Recipe: Pipeline (see [CONTEXT.md](CONTEXT.md)). Data source: the mock bank in `../../roadmap/payment_systems.py`.
