# Database migrations

The application creates tables on startup for local development. Production should initialize PostgreSQL using Alembic before enabling traffic.

Recommended environment:

```text
DATABASE_URL=postgresql+psycopg2://<user>:<password>@<india-host>/<database>
REDIS_URL=redis://<india-host>:6379/0
STORAGE_ROOT=/var/lib/starr-claims/uploads
```

Tables:
- `claim_jobs`: claim status, result JSON, retry count and timestamps
- `stored_documents`: source URL, secure path, SHA-256 and byte size
