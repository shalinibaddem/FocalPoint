# Day 1 Deliverable Checklist

- [x] 60 claims inventoried and indexed
- [x] 286 claim files identified: 144 PDFs and 142 JPGs
- [x] PDF and image metadata, hashes and duplicate candidates generated
- [x] 20-claim gold set validated
- [x] Three policy PDFs reviewed and mapped to versioned clause data
- [x] SOAP operations, session renewal and idempotency documented
- [x] FastAPI application scaffolded
- [x] PostgreSQL-compatible persistence and Redis/Celery configuration added
- [x] Secure SHA-256 file storage added
- [x] Health/readiness endpoints added
- [x] Exact evaluator POST and status contracts implemented
- [x] CLM001 representative vertical slice implemented
- [x] Dataset, gold-set, policy, architecture and residency documentation prepared

## Run the Day 1 Evals

```powershell
& '.\.venv\Scripts\python.exe' scripts\inventory_dataset.py
& '.\.venv\Scripts\python.exe' scripts\baseline_gold_set.py
& '.\.venv\Scripts\python.exe' scripts\discover_policies.py
& '.\.venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider
```
