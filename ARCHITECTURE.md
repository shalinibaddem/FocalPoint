# System Architecture

## System diagram

```text
Officer / evaluator
        |
        v
FastAPI API ---- PostgreSQL / SQLite
   |                  |  claim jobs, extraction, adjudication, audit events
   |                  |
   +--> Redis --> Celery worker
                    |       |
                    |       +--> Secure document storage + SHA-256 dedupe
                    |       +--> PDF text/OCR -> page classification and extraction
                    |       +--> Deterministic Decimal policy rules + citations
                    |       +--> Fraud/quality signals
                    +----------> SOAP adapter (policy lookup, authorized submit, reconciliation)
```
![alt text](image.png)
## Component boundaries

- `backend/app/main.py`: FastAPI health/readiness, evaluator hook, status, officer queue/detail/action API.
- `backend/app/worker.py`: asynchronous download, persistence, extraction, policy lookup, adjudication, retry state and final result persistence.
- `backend/app/extraction.py`: page classification, OCR/native-text extraction, field/line-item provenance and conservative quality signals.
- `backend/app/adjudication.py`: versioned rules loaded from `evals/policy_discovery.json`, money arithmetic, clause citations and review gates.
- `backend/integrations/soap_adapter.py`: SOAP session renewal, policy lookup, decision/status adapter methods, bounded retry and `RequestId` support.
- SQLAlchemy models: durable job state, source documents and append-only human audit events.

## Data model

| Entity | Purpose | Important data |
|---|---|---|
| `claim_jobs` | Queue and result state | claim/policy IDs, status, result JSON, extraction JSON, adjudication JSON, officer action, progress and retry count |
| `stored_documents` | Stored inputs and exact duplicate evidence | source URL, storage path, SHA-256, byte size, claim ID |
| `audit_events` | Human decision history | action, prior/new value, reason, actor and timestamp |
| `claim_jobs.soap_submission_json` | Core-system workflow | stable request ID, submission state, core status/reference, payable and reconciliation marker |

Extraction evidence is separate from the evaluator's nested `result`, so the required status contract remains exactly `decision`, `payable_amount`, `fields`, and `fraud_flags`.

## Data residency and privacy

The requirement is for claim data to remain in India. For deployment, place the application, PostgreSQL, Redis, document/object storage, backups, logs, OCR/inference, and operational access in approved India-region infrastructure. The current local development setup uses SQLite and mounted local storage; this is not by itself a production residency guarantee. Do not send real claim documents to an unapproved external OCR/LLM API. Use encryption, least privilege, secret management, retention/deletion controls, and sanitized logs before pilot use.

## Design trade-offs

- **Deterministic money rules vs LLM arithmetic:** code performs caps, proportions, co-pay, sub-limits and aggregation with `Decimal`; models must not invent payable values. Uncertain policy/evidence cases route to `query` with clause references and review reasons.
- **Celery + Redis:** separates slow OCR/downloads from HTTP request handling and supports retry/progress persistence. It adds broker/worker operations and requires durable deployment configuration; Redis is not the source of truth because job state is persisted in the database.
- **SOAP retry and idempotency:** officer actions are persisted before submission with a stable SHA-256-derived request key; the adapter includes that key as `RequestId` and renews expired sessions. If a prior attempt is ambiguous, the API calls `GetClaimStatus` before another submit. Core-level idempotency behavior must be confirmed in deployment testing; unresolved outcomes stay `needs_reconciliation` for review.
- **Reliability:** job states/progress are persisted, transient worker errors are retried with bounded backoff, permanent errors are marked failed, and duplicate file metadata is idempotent. Local OCR is heuristic and not calibrated; failures or missing core facts should not produce an autonomous approval.
- **Cost:** no hosted LLM/vision API is currently called. Local OCR avoids per-token charges but consumes compute and may need better India-resident OCR for handwriting. Track per-stage latency and cost before increasing worker concurrency.

## Current limitations

- Page classification, line parsing and confidence values are heuristic; bounding boxes are not populated, near-duplicate image detection is absent, and fraud flags are review signals rather than conclusions.
- Waiting-period exceptions, disease onset, continuous-coverage history, policy-year exhaustion and ambiguous exclusions require an officer.
- M7/M7b is intentionally unimplemented until the exact portal change details and test examples are available.
- Officer endpoints are protected by a configured shared bearer API key and a browser workbench at `/workbench`; this is not per-user identity or role-based access. Put the API behind client SSO/identity, audit the authenticated principal, rate-limit, and use TLS before real-data access.
- The workbench shows extracted source-page references and can preview stored PDFs/photos; current extraction does not populate bounding boxes or automatically jump/highlight exact regions.
- Officer action submission/reconciliation is wired to the SOAP adapter when credentials are configured. Missing credentials leave the decision logged with status `unavailable`; ambiguous failures remain `needs_reconciliation` and must be reconciled before business retry.
