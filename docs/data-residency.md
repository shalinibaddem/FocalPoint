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

The public Render demo is deployed in Oregon, and Render does not offer an India region. It is not an approved location for real claim data. Move the application, database, queue, storage, logs, and backups to client-approved India-hosted infrastructure before using real documents. The source code alone cannot certify the region of any future live deployment.
