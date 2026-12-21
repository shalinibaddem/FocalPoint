# India Data Residency

All production copies of claim documents and derived data must remain in India-region infrastructure:

- PostgreSQL database and replicas
- Redis queue and broker metadata
- Celery worker runtime and temporary processing files
- Original and normalized document storage
- OCR/vision model hosting and model caches
- Application, worker and access logs
- Backups and disaster-recovery copies
- Audit records and extracted-field provenance

The local SQLite and filesystem configuration is for development only. Production deployments must use India-hosted PostgreSQL, Redis and encrypted object/storage services. Credentials and encryption keys must be managed outside Git and outside application source.
