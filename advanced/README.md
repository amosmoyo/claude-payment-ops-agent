# Advanced: One Example per Missing Skill

Every gap from my "what we haven't done" list, as a small, commented, runnable example.
They all reuse the SunPoa Solar shop bot from [../concepts/](../concepts/) (or my payment data).

| # | Gap | File | What it proves (tested) |
|---|---|---|---|
| 1-2 | Budget stop + repeated-failure stop | [01_budget_and_failures.py](01_budget_and_failures.py) | A $0.002 budget stops after 1 call; a broken order system stops after the **same call fails twice** and hands over to a human |
| 3 | Prompt caching | [02_prompt_caching.py](02_prompt_caching.py) | One line (`cache_control`) saved **44%** over 3 turns; turns 2-3 read 1,247+ tokens from the cache |
| 4 | Memory summaries | [03_memory_summary.py](03_memory_summary.py) | 12 messages compacted to 6 by the cheap model; name, town and order number **survived** |
| 5 | Reflection loop | [04_reflection.py](04_reflection.py) | Code checks caught a wrong price + markdown; fixed in 1 revision. Also a lesson: **my checker was wrong twice** (see below) |
| 6 | Embeddings / vector search | [05_embeddings.py](05_embeddings.py) | Questions phrased like customers talk: keyword search **3/5**, vector search **5/5** (free local model, no API key) |
| 7 | Multi-agent (router + specialists + handoff) | [06_multi_agent.py](06_multi_agent.py) | Cheap router sent 4 messages to the right place: sales, support, human, out of scope |
| 8 | Observability | [07_observability.py](07_observability.py) | Traces per task (spans, tokens, cost, request id) + metrics: success 5/5, p50 3.5s, p95 8.6s, $0.0056 per task |
| 9-10 | Deployment / end-to-end skeleton | [08_whatsapp_app.py](08_whatsapp_app.py) + [08_test_whatsapp_app.py](08_test_whatsapp_app.py) | FastAPI WhatsApp webhook: verification, **signature check**, dedup, memory per phone, STOP/START, AGENT handoff, masked phone numbers. **12/12 tests pass** |
| 11 | ICM in practice | [09_icm_workspace/](09_icm_workspace/AGENTS.md) | A weekly break-report pipeline: stages 01-02 are scripts with checks (found 2 breaks, flagged TXN1007), stage 03 waits for an agent + a manager's sign-off. `links.py`: 0 broken |

## How to run

```bash
python advanced/01_budget_and_failures.py
python advanced/02_prompt_caching.py
python advanced/03_memory_summary.py
python advanced/04_reflection.py
python advanced/05_embeddings.py          # first run downloads a ~70 MB model
python advanced/06_multi_agent.py
python advanced/07_observability.py       # traces go to advanced/logs/ (git-ignored)
python advanced/08_test_whatsapp_app.py   # tests the web app, no WhatsApp account needed
uvicorn 08_whatsapp_app:app --reload --app-dir advanced    # run the bot as a real web server

cd advanced/09_icm_workspace              # the ICM pipeline
python _tools/collect.py && python _tools/reconcile.py
python -I _tools/links.py
```
For stage 03 of the ICM pipeline: open Claude Code in `advanced/09_icm_workspace/` and say
"run the next stage". It reads `AGENTS.md` (via `CLAUDE.md`), sees 01 and 02 have passed,
and follows `stages/03_report/CONTEXT.md`.

Extra packages: `pip install fastapi fastembed` (uvicorn and httpx were already installed).

## Lessons these examples taught me

1. **Stop conditions belong in code.** The model really did retry the broken order tool;
   the failure tracker, not the model, stopped the loop.
2. **Caching is a prefix match.** Keep the system prompt byte-identical (`sort_keys=True`, no dates).
3. **Never trust an empty reply silently.** My first memory run printed nothing; now the code
   reports `stop_reason` and the content blocks, and leaves enough `max_tokens` for thinking.
4. **Test your checks like you test your agent.** My reflection checker was first **too strict**
   (rejected a correct total, KES 40,500) and then **too loose** (let a wrong KES 28,000 through).
   It now has its own self-test with known answers. The 2-round stop rule kept the strict version
   from looping forever.
5. **Use the cheap model for easy jobs** (routing, summarising), and the main model for answers.
6. **Multi-agent is a pattern, not a goal.** For 8 documents, one agent is enough; keep a split
   only if it beats one agent on the eval set.
7. **ICM: code what's exact, use a model only where judgment is needed,** and put a check at the
   end of every stage.
