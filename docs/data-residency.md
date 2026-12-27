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

## OCI Hyderabad attempt (2026-12-26)

The OCI tenancy reports `ap-hyderabad-1` as its `READY` home region, so Hyderabad is eligible for Always Free resources. The free A1 allowance is up to 2 OCPUs and 12 GB memory, with 200 GB combined boot and block volume storage in the home region. These are the Always Free caps; larger OCI service-limit values do not increase the free allowance.

Provisioning created a VCN, internet gateway, and public subnet for SSH access. OCI returned `Out of host capacity` for both a 2 OCPU / 12 GB and a 1 OCPU / 6 GB `VM.Standard.A1.Flex` launch in Hyderabad's only availability domain. No VM, boot volume, or public IP was created, and the app was not deployed to OCI. The existing Render demo therefore remains outside India. Do not use it with real claim documents. Retry the A1 launch when capacity is available or use another client-approved India deployment with an explicit cost allowance.
