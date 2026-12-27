# Starr Health Claims Copilot

Claims ingestion and adjudication prototype for the Starr Health assignment. See the feature-status table for scope and known limitations.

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
py -3.11 -m venv .venv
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

## Free demo deployment on Render

`render.yaml` defines a free demo stack with the API, a single-process Celery worker, Render Postgres and Render Key Value. To deploy it, push this repository to GitHub, create a **Blueprint** in Render, and select the repository. Render generates `WORKBENCH_API_KEY`; copy it from the service environment to sign in at `/workbench`.

This setup is for synthetic data and demonstrations. Render's free web service sleeps when idle, the worker stops with it, Redis queue state is in-memory, uploaded files live in temporary storage, and the free Postgres database expires after 30 days. Large OCR jobs may also exceed the free service's memory. Do not use it for real claims or rely on it to preserve demo data. The bundled worker runs beside the API in one free web service because Render does not offer a free background-worker service.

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
- `ARCHITECTURE.md`
- `docs/data-residency.md`
- `docs/soap_discovery.md`
- `docs/vertical_slice.md`
- `docs/rollout.md`
- `docs/day1_deliverable.md`
- `docs/oci-deployment.md` — India-hosted OCI free-tier deployment attempt and current capacity blocker
- `docs/e2e_test_coverage.md` — claims officer user story, journey, automated scenario coverage, and latest test execution record

## Current feature status

| Area | Status |
|---|---|
| Async upload/evaluator hook, durable progress and retries | Working; officer and evaluator uploads enter the queue, workbench polls visible progress, and exact evaluator status/result response contract is preserved |
| M2 ingestion and extraction | Implemented; multi-file upload, asynchronous progress/retries, page classification, structured fields, line items, and source-document/page references. OCR/extraction remains heuristic and handwritten Hindi is not supported |
| M3 adjudication | Partial; deterministic rules and source-clause citations cover supplied policy wording. LLM clause interpretation is not enabled because no India-resident inference endpoint/credentials are configured |
| M4 fraud and quality signals | Implemented for exact cross-claim file duplicates, near-duplicate image review candidates, impossible dates, conservative total mismatches, and cross-document name/age disagreement. Visual similarity is a review signal, not proof of fraud |
| M5 officer workbench | Implemented; queue, claim review, multi-file upload, source previews/page links, reasoned actions, and turnaround metrics. OCR bounding-box highlights are not available |
| M6 SOAP core adapter | Implemented and sandbox operations/session behavior discovered; live decision submission and idempotency still require client credentials and deployment-side verification |
| M7 change request | Implemented as a date-versioned rule set effective for admissions on/after 2027-01-01; pre-cutoff claims retain the prior claim classification and network co-pay behavior |
| M1 India residency | Partial; rollout/residency plan is documented and OCI Hyderabad is confirmed as the tenancy home region, but A1 Always Free host capacity was unavailable at deployment time. The live Render app, database, and queue remain in Oregon; do not use real claims there |
| G1 reproducible evals | Partial; extraction-only 20-claim gold-set and authored M7 rules evaluations are available. Queue, document, extraction, adjudication, worker, and submission-to-ready timings are recorded per claim. Worker infrastructure cost is an explicitly scoped estimate only when an hourly rate is configured; full shared-service cost allocation remains unavailable |
| G2 audit trail | Implemented; automated recommendations and officer actions are recorded. Human actor now comes from the authenticated bearer credential; optional per-officer keys are configurable with `OFFICER_API_KEYS_JSON` |

## Environment configuration

Copy `.env.example` to `.env` for local development and replace placeholders using environment-specific secrets. Settings include `APP_NAME`, `EVAL_HOOK_ENABLED`, `DATABASE_URL`, `REDIS_URL`, `STORAGE_ROOT`, `SOAP_ENDPOINT`, `SOAP_USERNAME`, `SOAP_PASSWORD`, and `WORKBENCH_API_KEY`. A long random `WORKBENCH_API_KEY` is required before workbench API use; never commit `.env` or live credentials. The example contains placeholders only.

## Officer workbench

- Open `/workbench` after starting the API. Enter the configured bearer key to load the queue and review claims. The New claim form accepts multiple PDF/JPG/PNG files and queues processing.
- `GET /api/claims` lists recent claims; `GET /api/claims/{claim_id}` returns extraction evidence, adjudication, core status and audit history.
- `GET /api/metrics` reports total claims, status counts and average observed turnaround.
- Each completed claim's adjudication record includes queue wait, document storage, extraction, adjudication, worker, and submission-to-ready durations. Current model inference cost is recorded as ₹0 because no hosted LLM/vision API is called; infrastructure cost is outside this estimate unless a worker rate is configured.
- `GET /api/claims/{claim_id}/documents` and `/documents/{filename}` expose stored inputs only with the bearer key. The browser supports PDF page navigation, photo preview, field/line-item links to source pages, and automatic progress refresh; exact OCR bounding-box highlights are not implemented.
- `POST /api/claims/{claim_id}/actions` records approve/reject/query/override with a mandatory reason and actor. Overrides require decision and amount. Authorized actions are submitted to SOAP when credentials are configured; ambiguous failures stay `needs_reconciliation` and a repeated action checks core status before resubmission.
- `GET /api/session` returns the authenticated actor ID. `WORKBENCH_API_KEY` identifies the administrator; optional `OFFICER_API_KEYS_JSON` maps named officer IDs to individual bearer keys. The action endpoint ignores any client-supplied actor value and audits the authenticated identity.
- `INFRASTRUCTURE_COST_INR_PER_HOUR` enables an explicitly scoped worker elapsed-time estimate. It excludes idle capacity and shared API/database/queue/storage/network expenses, so it is not a full cost-per-claim figure.

### M7 Starr Health policy-year changes

- Rule version is selected by **admission date**: claims admitted before 2027-01-01 retain existing claim type and co-pay rules; the new version applies on and after that date. Existing queued claims are not bulk-updated or re-adjudicated, so they continue with the date-appropriate rules when processed or reviewed.
- Starting 2027-01-01, a claim is classified as `daycare` when the discharge summary contains “day care”/“day-care” or admission and discharge are on the same calendar date. Day-care bypasses room-rent caps and their proportionate deductions only; clause 5.1 non-payables, waiting periods, cataract sub-limits, and applicable age co-pay remain active. Claim type appears in the workbench and decision reason.
- Starting 2027-01-01, a non-network hospital adds 15 percentage points after other bill adjustments. This stacks with age-based co-pay but is capped at 30% total. The evaluator hook still takes the existing `network` boolean and adds only `claim_type` to its result. Workbench uploads can set known network status; unknown status can be confirmed once by an officer with an audited reason and the claim is reprocessed before any officer/core decision.
- Re-run the authored rule cases with `& '.\.venv\Scripts\python.exe' scripts\evaluate_m7_rules.py`. The five synthetic cases cover same-day and explicit day-care, non-network, Senior stacking/cap, and both changes together. This suite is deterministic rules coverage, not extraction accuracy or production adjudication validation.

| M7 rule-eval metric | Before (2026 rule version) | After (2027 rule version) |
|---|---:|---:|
| Authored cases | 5 | 5 |
| Expected payable matches | — | **5/5** |
| Expected type / decision / payable matches | — | **5/5** |
| Claim types | 5 inpatient, 0 day-care | 2 inpatient, 3 day-care |
| Payable total / mean | ₹128,800 / ₹25,760 | ₹163,500 / ₹32,700 |

The before/after comparison uses the same five inputs, shifting admission dates to 2026 for the prior-version control and using 2027 dates plus supplied network values for the revised run. It is not a comparison of the unrelated extraction-only gold-set accuracy metric. Per-case results are in [evals/m7_rule_evaluation.md](evals/m7_rule_evaluation.md); inputs are in [evals/m7_rule_cases.json](evals/m7_rule_cases.json).

Automated recommendation events are recorded with the rule/policy outcome, then human actions are appended separately. Named bearer keys establish an authenticated actor but do not replace client SSO or role-based authorization. Put the service behind client SSO, TLS, rate limits and auditable identity before real health data is used. The required `POST /api/eval/claims`, `status_url`, and GET result contract are unchanged.

## Test and evaluation status

Run all tests with the command in Setup/Reproduce Discovery. Latest full extraction-only evaluation: **20/20** predictions, **0** processing errors, **35%** decision accuracy (7/20), payable MAE **₹37,633.35**; field F1: patient name **0.9500**, admission date **0.8000**, discharge date **0.9500**, diagnosis **0.7000**, total billed **0.8571**. It does not use SOAP policy context and is not validation of policy adjudication. M7-specific before/after results are reported separately above. These numbers are diagnostic and not production performance claims.

## AI usage log

- AI coding assistance was used to inspect the repository, implement workbench/API changes, draft regression tests, and update architecture and setup documentation.
- Verification performed: the latest full pytest run passed **57 tests** with three deprecation warnings (see [`docs/e2e_test_coverage.md`](docs/e2e_test_coverage.md) for scenarios and the run record). A real browser run, sandbox/deployment, and clean-checkout smoke test remain outstanding.

## Metrics

- `GET /api/metrics` reports total claims, status counts, and observed average turnaround.
