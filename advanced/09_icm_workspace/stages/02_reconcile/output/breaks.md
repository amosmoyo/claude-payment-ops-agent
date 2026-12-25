# Breaks - every transaction classified by the break rules, this run

| Ref | Amount | Facts | Classification | Action |
|---|---|---|---|---|
| TXN1001 | 5000 KES | SUCCESS / posted=no / PENDING_SETTLEMENT | SETTLING | wait for settlement |
| TXN1002 | 12000 ETB | TIMEOUT / posted=no / REVERSED | UNKNOWN | query the switch for the final outcome |
| TXN1003 | 250000 UGX | FAILED / posted=no / NONE | OK | none: nothing moved |
| TXN1004 | 7500 KES | SUCCESS / posted=no / NONE | BREAK | escalate to recon team: money left, ledger has nothing |
| TXN1005 | 3000 ETB | FAILED / posted=yes / NONE | BREAK | reverse the debit (needs human approval) |
| TXN1006 | 40000 UGX | SUCCESS / posted=yes / NONE | OK | none |
| TXN1007 | 1200 KES | SUCCESS / posted=yes / NONE | OK SUSPICIOUS | none |

Totals: BREAK 2, OK 3, SETTLING 1, UNKNOWN 1
