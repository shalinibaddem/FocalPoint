# Claims Copilot Architecture

This document describes the implemented prototype and its intended deployment shape. The local setup uses SQLite and filesystem storage. A production or pilot deployment must place all claim data and processing in approved India-region infrastructure.

## System architecture

![Claims Copilot system architecture](architecture-system.png)

The database is the source of truth for job state and the officer workflow. Redis transports Celery tasks; it does not replace persisted progress or results. Document storage is abstracted so the local filesystem can be replaced with India-resident object storage for deployment.

## Claim ingestion and evaluation flow

![Claim data flow from submission through policy checks and officer review](architecture-data-flow.svg)

Processing status (`queued`, `processing`, `ready`, `failed`) is separate from the decision (`approve`, `partial`, `reject`, `query`). Extraction provenance and adjudication evidence are stored alongside the job and do not change the required nested evaluator result shape.

## Main components and data

| Component | Responsibility | Implementation |
|---|---|---|
| API and workbench | Evaluation hook, status/detail/queue, authenticated documents and officer actions | `backend/app/main.py`, `frontend/workbench.html` |
| Worker | Download, extraction, policy lookup, adjudication, retries, persistence | `backend/app/worker.py` |
| Extraction | PDF text/OCR, image OCR, page classification, field and line-item provenance, quality signals | `backend/app/extraction.py` |
| Policy rules | Versioned rule values, Decimal calculations, citations and review reasons | `backend/app/adjudication.py`, `evals/policy_discovery.json` |
| SOAP adapter | Session renewal, bounded retries, policy lookup, decision submission and status reconciliation | `backend/integrations/soap_adapter.py` |
| Persistence | Job state, results, evidence, source document metadata and audit history | SQLAlchemy models in `backend/app/db_models.py` |
| Queue | Durable task dispatch between API and worker | Celery with Redis broker |

The main persisted records are:

- `claim_jobs`: identifiers, processing state/progress, evaluator result, extraction evidence, adjudication evidence, officer action and SOAP submission state.
- `stored_documents`: source identity, storage path, byte size and SHA-256 hash for exact duplicate checks.
- `audit_events`: officer action, prior/new value, reason, actor and timestamp.

## Deployment and data flow boundaries

The repository's local SQLite and filesystem defaults are for development and do not establish production residency. For deployment, keep the application, database, queue, document storage, backups, logs, OCR/inference and operational access in approved India-region infrastructure. Use TLS, encryption at rest, least-privilege identities, secret management, retention/deletion controls and sanitized logs. No hosted LLM or vision API is currently called.

## Reliability and decision boundaries

- Slow document processing runs outside the API request in Celery tasks. Job stages and outcomes are persisted; transient failures receive bounded retries and permanent failures become `failed`.
- Policy arithmetic uses `Decimal` and supported discovered rules. Missing policy facts or ambiguous waiting-period/exclusion conditions route to officer review rather than an invented automatic answer.
- OCR, page classification and line-item parsing are heuristic. OCR bounding boxes are not retained. Exact file hashes and conservative 64-bit difference-hash image matches across claims are recorded; near-image matches are review candidates, not fraud findings.
- Officer routes accept the administrator bearer key or configured per-officer bearer keys. Audit actor IDs come from the authenticated key and ignore client-supplied identity. This does not provide SSO or role-based access; production use still requires client identity integration.
- SOAP actions use a persisted stable `RequestId`. Ambiguous outcomes are reconciled before resubmission. Core-side idempotency and live sandbox behavior still require deployment verification.
- M7/M7b is not implemented because its exact claim type, rule details and evaluation examples have not been supplied.
