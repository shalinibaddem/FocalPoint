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

The public Render demo is not an approved production location for claim data. Its service region has not been confirmed from the repository or the publicly accessible workbench. Do not upload real claim documents to that demo; verify the Render service and every backing resource's region in the authenticated deployment settings before using any real data. The source code alone cannot certify the region of a live service.
