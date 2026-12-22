from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import httpx
from sqlalchemy.exc import OperationalError

from backend.app.celery_app import celery_app
from backend.app.database import SessionLocal
from backend.app.db_models import ClaimJob, StoredDocument
from backend.app.storage import SecureFileStorage
from backend.app.config import get_settings
from backend.app.extraction import extract_from_paths


def _set_progress(job: ClaimJob, stage: str, percent: int, message: str) -> None:
    job.progress_stage = stage
    job.progress_percent = percent
    job.progress_message = message


def _is_transient_error(exc: Exception) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError, OperationalError, TimeoutError, ConnectionError)):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500


@celery_app.task(bind=True, max_retries=3)
def process_claim_job(self, claim_id: str, policy_number: str, files: list[str]) -> dict:
    """Persist claim files, OCR/render documents, extract fields and persist the result."""
    del policy_number
    db = SessionLocal()
    storage = SecureFileStorage(get_settings().storage_root)
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one()
        job.status = "processing"
        job.retry_count = self.request.retries + 1
        job.error = None
        _set_progress(job, "downloading", 5, "Preparing to store claim documents")
        db.commit()

        stored_paths: list[Path] = []
        for index, source_url in enumerate(files):
            path, digest, byte_size = storage.store_url(claim_id, source_url)
            stored_paths.append(path)
            existing_document = db.query(StoredDocument).filter(
                StoredDocument.claim_id == claim_id,
                StoredDocument.sha256 == digest,
            ).one_or_none()
            if existing_document is None:
                db.add(StoredDocument(
                    claim_id=claim_id,
                    source_url=source_url,
                    stored_path=str(path),
                    sha256=digest,
                    byte_size=byte_size,
                ))
            percent = 10 + int(40 * (index + 1) / max(len(files), 1))
            _set_progress(job, "downloading", percent, f"Stored document {index + 1} of {len(files)}")
            db.commit()

        _set_progress(job, "extracting", 60, "Classifying pages and extracting claim fields")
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
            "extraction": {"pages": [], "fields": [], "line_items": []},
        }
        extraction = result.pop("extraction", {"pages": [], "fields": [], "line_items": []})
        job.status = "ready"
        job.result_json = result
        job.extraction_json = extraction
        job.error = None
        job.progress_stage = "complete"
        job.progress_percent = 100
        job.progress_message = "Extraction complete"
        db.commit()
        return result
    except Exception as exc:
        db.rollback()
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one_or_none()
        if job is not None:
            job.retry_count = self.request.retries + 1
            if _is_transient_error(exc) and self.request.retries < self.max_retries:
                job.status = "processing"
                job.error = f"Retrying after transient {type(exc).__name__}"
                _set_progress(job, "retrying", job.progress_percent, "Temporary failure; retry scheduled")
                db.commit()
                raise self.retry(exc=exc, countdown=min(2 ** self.request.retries, 30))

            job.status = "failed"
            job.error = f"{type(exc).__name__}: {exc}"
            _set_progress(job, "failed", job.progress_percent, "Claim processing failed")
            db.commit()
        raise
    finally:
        db.close()
