from __future__ import annotations

import json
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import httpx
from sqlalchemy.exc import OperationalError

from backend.app.celery_app import celery_app
from backend.app.adjudication import adjudicate_claim, classify_claim_type
from backend.app.database import SessionLocal
from backend.app.db_models import AuditEvent, ClaimJob, StoredDocument
from backend.app.image_hash import difference_hash, hash_distance
from backend.app.storage import SecureFileStorage
from backend.app.config import get_settings
from backend.app.extraction import extract_from_paths
from backend.integrations.soap_adapter import SoapAdapter, SoapCoreError


def _set_progress(job: ClaimJob, stage: str, percent: int, message: str) -> None:
    job.progress_stage = stage
    job.progress_percent = percent
    job.progress_message = message


def _is_transient_error(exc: Exception) -> bool:
    if isinstance(exc, SoapCoreError):
        return True
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError, OperationalError, TimeoutError, ConnectionError)):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500


@celery_app.task(bind=True, max_retries=3)
def process_claim_job(self, claim_id: str, policy_number: str, files: list[str], network: bool | None = None) -> dict:
    """Persist claim files, OCR/render documents, extract fields and persist the result."""
    task_started = time.perf_counter()
    db = SessionLocal()
    storage = SecureFileStorage(get_settings().storage_root)
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one()
        submitted_at = job.created_at
        if network is not None:
            job.network = network
        effective_network = job.network
        job.status = "processing"
        job.retry_count = self.request.retries + 1
        job.error = None
        job.adjudication_json = None
        _set_progress(job, "downloading", 5, "Preparing to store claim documents")
        db.commit()

        stored_paths: list[Path] = []
        duplicate_files: list[dict] = []
        download_started = time.perf_counter()
        for index, source_url in enumerate(files):
            path, digest, byte_size = storage.store_url(claim_id, source_url)
            stored_paths.append(path)
            visual_hash = difference_hash(path.read_bytes()) if path.suffix.lower() in {".jpg", ".jpeg", ".png"} else None
            prior_document = db.query(StoredDocument).filter(
                StoredDocument.sha256 == digest,
                StoredDocument.claim_id != claim_id,
            ).first()
            if prior_document is not None:
                duplicate_files.append({
                    "source_file": path.name,
                    "matching_claim_id": prior_document.claim_id,
                    "sha256": digest,
                    "match_type": "exact_file_hash",
                })
            elif visual_hash:
                prior_images = db.query(StoredDocument).filter(
                    StoredDocument.visual_hash.is_not(None),
                    StoredDocument.claim_id != claim_id,
                ).all()
                closest = min(
                    ((hash_distance(visual_hash, prior.visual_hash), prior) for prior in prior_images),
                    default=None,
                    key=lambda pair: pair[0],
                )
                if closest and 0 < closest[0] <= 3:
                    distance, prior = closest
                    duplicate_files.append({
                        "source_file": path.name,
                        "matching_claim_id": prior.claim_id,
                        "visual_hash_distance": distance,
                        "match_type": "near_duplicate_image_review_candidate",
                    })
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
                    visual_hash=visual_hash,
                    byte_size=byte_size,
                ))
            percent = 10 + int(40 * (index + 1) / max(len(files), 1))
            _set_progress(job, "downloading", percent, f"Stored document {index + 1} of {len(files)}")
            db.commit()
        download_seconds = time.perf_counter() - download_started

        extraction_started = time.perf_counter()
        _set_progress(job, "extracting", 60, "Classifying pages and extracting claim fields")
        db.commit()

        result = extract_from_paths(stored_paths, duplicate_files=duplicate_files) if stored_paths else {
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
            "fraud_evidence": [],
            "extraction": {"pages": [], "fields": [], "line_items": []},
        }
        extraction = result.pop("extraction", {"pages": [], "fields": [], "line_items": []})
        fraud_evidence = result.pop("fraud_evidence", [])
        page_texts = result.pop("_page_texts", [])
        discharge_summary_texts = [page.get("text", "") for page in extraction.get("pages", [])
                                   if page.get("document_type") == "discharge"]
        extraction_seconds = time.perf_counter() - extraction_started
        adjudication_started = time.perf_counter()
        settings = get_settings()
        if settings.soap_username and settings.soap_password:
            adapter = SoapAdapter(
                endpoint=settings.soap_endpoint,
                username=settings.soap_username,
                password=settings.soap_password,
            )
            policy_context = adapter.get_policy(policy_number)
            adjudication = adjudicate_claim(
                policy_context=policy_context,
                fields=result["fields"],
                line_items=extraction["line_items"],
                page_texts=page_texts,
                network=effective_network,
                discharge_summary_texts=discharge_summary_texts,
            )
            adjudication["fraud_evidence"] = fraud_evidence
            result["decision"] = adjudication["decision"]
            result["payable_amount"] = adjudication["payable_amount"]
            result["claim_type"] = adjudication.get("claim_type", classify_claim_type(result["fields"], discharge_summary_texts))
        else:
            adjudication = {
                "status": "unavailable",
                "policy_id": None,
                "review_reasons": ["SOAP policy lookup is not configured; no policy decision was made"],
                "claim_type": classify_claim_type(result["fields"], discharge_summary_texts),
                "decision_reason": "No policy recommendation: SOAP policy lookup is unavailable.",
                "line_items": [],
                "fraud_evidence": fraud_evidence,
            }
            result["decision"] = "query"
            result["payable_amount"] = Decimal("0.00")
            result["claim_type"] = adjudication["claim_type"]
        adjudication_seconds = time.perf_counter() - adjudication_started
        configured_hourly_cost = settings.infrastructure_cost_inr_per_hour.strip()
        estimated_worker_cost: str | None = None
        if configured_hourly_cost:
            try:
                hourly_cost = Decimal(configured_hourly_cost)
                if hourly_cost >= 0:
                    estimated_worker_cost = str(
                        (hourly_cost * Decimal(str(time.perf_counter() - task_started)) / Decimal("3600"))
                        .quantize(Decimal("0.01"))
                    )
            except Exception:
                estimated_worker_cost = None
        processing_metrics = {
            "queue_wait_seconds": round(max(0.0, (datetime.utcnow() - submitted_at).total_seconds()), 4),
            "document_storage_seconds": round(download_seconds, 4),
            "classification_and_extraction_seconds": round(extraction_seconds, 4),
            "policy_lookup_and_adjudication_seconds": round(adjudication_seconds, 4),
            "total_worker_seconds": round(time.perf_counter() - task_started, 4),
            "submission_to_ready_seconds": round(max(0.0, (datetime.utcnow() - submitted_at).total_seconds()), 4),
            "model_inference_cost_inr": "0.00",
            "model_inference_cost_scope": "No hosted LLM or vision API is currently called; infrastructure cost is not included.",
            "estimated_worker_infrastructure_cost_inr": estimated_worker_cost,
            "infrastructure_cost_rate_inr_per_hour": configured_hourly_cost or None,
            "infrastructure_cost_scope": "Worker elapsed-time estimate only; excludes API, database, queue, storage, network and idle capacity.",
            "cost_estimate_status": "configured_estimate" if estimated_worker_cost is not None else "infrastructure_rate_not_configured",
        }
        adjudication["processing_metrics"] = processing_metrics
        job.status = "ready"
        job.result_json = json.loads(json.dumps(result, default=str))
        job.extraction_json = json.loads(json.dumps(extraction, default=str))
        job.adjudication_json = json.loads(json.dumps(adjudication, default=str))
        job.error = None
        job.progress_stage = "complete"
        job.progress_percent = 100
        job.progress_message = "Extraction complete"
        db.add(AuditEvent(
            claim_id=claim_id,
            action="automated_recommendation",
            previous_value=None,
            new_value={
                "decision": str(result["decision"]),
                "payable_amount": str(result["payable_amount"]),
                "policy_id": adjudication.get("policy_id"),
                "processing_metrics": processing_metrics,
            },
            reason="System recommendation from extracted claim evidence and available policy rules; officer review required.",
            performed_by="claims-copilot",
        ))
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
