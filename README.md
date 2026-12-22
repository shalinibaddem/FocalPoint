# Starr Health Claims Copilot

Day 1 implementation for the Starr Health claims ingestion, discovery and API foundation.

## Workspace Overview

- `1797832538736-starr_claims_v1/` — supplied claims, policies and gold set
- `backend/` — FastAPI application, worker, storage and SOAP integration
- `scripts/` — reproducible dataset, gold-set and policy discovery scripts
- `evals/` — machine-readable inventory, baseline and policy reports
- `docs/` — discovery, architecture, residency and rollout documentation
- `tests/` — SOAP, API and representative-claim tests

## Day 1 Status

- 60 claims and 286 files inventoried
- 20 gold claims validated
- Three policy wordings mapped to versioned clauses
- SOAP sandbox operations and session behavior verified
- FastAPI evaluation hook and persisted statuses implemented
- CLM001 vertical-slice extraction implemented

## Setup

```powershell
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
Copy-Item .env.example .env
& '.\.venv\Scripts\python.exe' -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

Never commit `.env`, live SOAP passwords or session tokens. `SOAP_USERNAME` and `SOAP_PASSWORD` must come from environment variables or a secret manager.

## Required Evaluation API

Submit a claim:

```text
POST /api/eval/claims
{
	"claim_id": "CLM001",
	"policy_number": "STH2400074",
	"files": ["/absolute/or/relative/path.pdf"],
	"network": true
}
```

Response:

```json
{"status_url": "/api/eval/claims/CLM001/status"}
```

Status contract:

```text
GET /api/eval/claims/{claim_id}/status
```

Only `queued`, `processing`, `ready` or `failed` may be returned as processing status.

## Docker Compose

```powershell
docker compose up --build
```

Production PostgreSQL, Redis, storage and backups must be located in India-region infrastructure.

## Reproduce Discovery

```powershell
& '.\.venv\Scripts\python.exe' scripts\inventory_dataset.py
& '.\.venv\Scripts\python.exe' scripts\baseline_gold_set.py
& '.\.venv\Scripts\python.exe' scripts\evaluate_gold_set.py
& '.\.venv\Scripts\python.exe' scripts\discover_policies.py
& '.\.venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider
```

`evaluate_gold_set.py` runs the current pipeline over the 20 gold claims and writes
`evals/gold_set_predictions.json` plus a Markdown summary with per-field precision,
recall and F1, decision accuracy, payable MAE, prediction coverage and per-claim differences.
The report shows the payable-MAE denominator and explicitly flags missing/error predictions
so a partial run cannot appear complete. Use
`--limit 1` for a quick smoke run; limited runs write to explicitly labeled
`*_sample_1` reports and do not replace the full-set outputs. This is a baseline of the currently implemented
heuristics, not a production accuracy claim. The report flags (but does not alter)
the CLM001 gold decision inconsistency: its expected payable is below total billed,
while the brief defines `approve` as payment in full.

## Documentation

- `docs/discovery.md`
- `docs/architecture.md`
- `docs/data-residency.md`
- `docs/soap_discovery.md`
- `docs/vertical_slice.md`
- `docs/rollout.md`
- `docs/day1_deliverable.md`
