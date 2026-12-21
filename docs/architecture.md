# Step 5 Architecture

## Request flow

1. `POST /api/eval/claims` validates the claim, policy number and file URLs.
2. The claim job is persisted with status `queued`.
3. Background/queue processing transitions it to `processing`.
4. Files are downloaded or read from local paths, stored securely, and SHA-256 hashed.
5. Document metadata is persisted.
6. The job moves to `ready` with a typed result or `failed` with an error.

## Components

- FastAPI API and evaluation hook
- Pydantic request/result contracts
- SQLAlchemy PostgreSQL-compatible persistence; SQLite is the local default
- Redis/Celery configuration for distributed workers
- Local mounted secure storage abstraction, replaceable by India-hosted object storage
- SOAP core adapter for later decision submission

## Status separation

Processing status is separate from adjudication decisions:

- Processing: `queued | processing | ready | failed`
- Decision: `approve | partial | reject | query`

This prevents a queued claim or processing failure from being interpreted as an insurance decision.
