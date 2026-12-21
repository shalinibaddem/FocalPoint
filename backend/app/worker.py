from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from backend.app.celery_app import celery_app
from backend.app.database import SessionLocal
from backend.app.db_models import ClaimJob, StoredDocument
from backend.app.storage import SecureFileStorage
from backend.app.config import get_settings
from backend.app.extraction import extract_from_paths


@celery_app.task(bind=True, max_retries=3)
def process_claim_job(self, claim_id: str, policy_number: str, files: list[str]) -> dict:
    """Persist claim files, OCR/render documents, extract fields and persist the result."""
    del policy_number
    db = SessionLocal()
    storage = SecureFileStorage(get_settings().storage_root)
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one()
        job.status = "processing"
        job.retry_count += 1
        db.commit()

        stored_paths: list[Path] = []
        for source_url in files:
            path, digest, byte_size = storage.store_url(claim_id, source_url)
            stored_paths.append(path)
            db.add(StoredDocument(
                claim_id=claim_id,
                source_url=source_url,
                stored_path=str(path),
                sha256=digest,
                byte_size=byte_size,
            ))
        db.commit()

        result = extract_from_paths(stored_paths) if stored_paths else {
            "decision": "query",
            "payable_amount": Decimal("0"),
            "fields": {
                "patient_name": None,
                "admission_date": None,
                "discharge_date": None,
                "diagnosis": None,
                "total_billed": None,
            },
            "fraud_flags": [],
        }
        job.status = "ready"
        job.result_json = result
        job.error = None
        db.commit()
        return result
    except Exception as exc:
        db.rollback()
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one_or_none()
        if job is not None:
            job.status = "failed"
            job.error = f"{type(exc).__name__}: {exc}"
            db.commit()
        raise
    finally:
        db.close()
