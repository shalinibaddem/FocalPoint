from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse
import hashlib
import hmac
from statistics import mean

from backend.app.config import get_settings
from backend.app.adjudication import RULES_EFFECTIVE_DATE
from backend.app.database import SessionLocal, init_db
from backend.app.db_models import AuditEvent, ClaimJob, StoredDocument
from backend.app.image_hash import difference_hash
from backend.app.models import (
    ClaimDocument,
    ClaimStatusResponse,
    EvalSubmitResponse,
    HealthResponse,
    OfficerActionRequest,
    NetworkStatusUpdate,
    ReadinessResponse,
)
from backend.app.worker import process_claim_job
from backend.integrations.soap_adapter import SoapAdapter

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.5.0")

@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse(url="/workbench", status_code=307)


def require_workbench_auth(authorization: str | None = Header(default=None)) -> str:
    current_settings = get_settings()
    configured_key = current_settings.workbench_api_key
    try:
        officers = json.loads(current_settings.officer_api_keys_json or "{}")
    except json.JSONDecodeError:
        officers = {}
    if not isinstance(officers, dict):
        officers = {}
    supplied_key = authorization.removeprefix("Bearer ") if authorization and authorization.startswith("Bearer ") else ""
    if not configured_key and not officers:
        raise HTTPException(status_code=503, detail="Workbench authentication is not configured")
    if configured_key and supplied_key and hmac.compare_digest(supplied_key, configured_key):
        return "workbench-admin"
    for actor, api_key in officers.items():
        if (isinstance(actor, str) and actor.strip() and isinstance(api_key, str) and api_key
                and supplied_key and hmac.compare_digest(supplied_key, api_key)):
            return actor
    raise HTTPException(status_code=401, detail="Unauthorized", headers={"WWW-Authenticate": "Bearer"})


def _document_summary(document: StoredDocument) -> dict:
    # Extraction references the stored path's basename, which includes the
    # content hash added by SecureFileStorage. Use that same name for matching.
    stored_filename = Path(document.stored_path).name
    return {
        "filename": stored_filename,
        "source_file": stored_filename,
        "sha256": document.sha256,
        "byte_size": document.byte_size,
    }


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health", response_model=HealthResponse)
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/session")
def current_session(actor: str = Depends(require_workbench_auth)) -> dict:
    return {"actor": actor}


@app.get("/ready", response_model=ReadinessResponse)
@app.get("/api/health/ready", response_model=ReadinessResponse)
def readiness() -> dict:
    db_ok = True
    try:
        db = SessionLocal()
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db.close()
    except Exception:
        db_ok = False

    storage_ok = False
    try:
        root = Path(settings.storage_root)
        root.mkdir(parents=True, exist_ok=True)
        storage_ok = root.is_dir()
    except Exception:
        pass

    return {"status": "ready" if db_ok and storage_ok else "not_ready", "database": db_ok, "storage": storage_ok}


@app.post("/api/eval/claims", response_model=EvalSubmitResponse)
def submit_eval_claim(payload: ClaimDocument) -> dict:
    if not settings.eval_hook_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Evaluation hook disabled")

    db = SessionLocal()
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == payload.claim_id).one_or_none()
        if job is None:
            job = ClaimJob(claim_id=payload.claim_id, policy_number=payload.policy_number, status="queued", network=payload.network)
            db.add(job)
        else:
            job.policy_number = payload.policy_number
            job.network = payload.network
            job.status = "queued"
            job.result_json = None
            job.extraction_json = None
            job.adjudication_json = None
            job.officer_action_json = None
            job.soap_submission_json = None
            job.error = None
        job.progress_stage = "queued"
        job.progress_percent = 0
        job.progress_message = "Waiting to process"
        db.commit()
    finally:
        db.close()

    try:
        process_claim_job.delay(payload.claim_id, payload.policy_number, payload.files, payload.network)
    except Exception as exc:
        db = SessionLocal()
        try:
            job = db.query(ClaimJob).filter(ClaimJob.claim_id == payload.claim_id).one()
            job.status = "failed"
            job.error = f"Queue dispatch failed: {type(exc).__name__}"
            job.progress_stage = "queue_failed"
            job.progress_message = "Unable to enqueue claim for processing"
            db.commit()
        finally:
            db.close()
        raise HTTPException(status_code=503, detail="Claim processing queue unavailable") from exc

    status_url = f"/api/eval/claims/{payload.claim_id}/status"
    return {"status_url": status_url}


@app.post("/api/claims", dependencies=[Depends(require_workbench_auth)])
async def upload_claim(
    claim_id: str = Form(min_length=1, max_length=128),
    policy_number: str = Form(min_length=1, max_length=128),
    files: list[UploadFile] = File(min_length=1),
    network: str = Form(default="unknown"),
) -> dict:
    """Accept officer uploads and enqueue the same async pipeline as eval claims."""
    if len(files) > 20:
        raise HTTPException(status_code=413, detail="Upload up to 20 documents per claim")
    if network not in {"unknown", "true", "false"}:
        raise HTTPException(status_code=422, detail="network must be true, false, or unknown")
    network_value = None if network == "unknown" else network == "true"

    allowed_extensions = {".pdf", ".jpg", ".jpeg", ".png"}
    storage_root = Path(get_settings().storage_root).resolve()
    claim_dir = (storage_root / claim_id).resolve()
    if not claim_dir.is_relative_to(storage_root):
        raise HTTPException(status_code=422, detail="Invalid claim ID")

    db = SessionLocal()
    saved_paths: list[Path] = []
    try:
        existing = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one_or_none()
        if existing is not None:
            raise HTTPException(status_code=409, detail="Claim ID already exists")

        claim_dir.mkdir(parents=True, exist_ok=True)
        source_paths: list[str] = []
        seen_digests: set[str] = set()
        for upload in files:
            original_name = Path(upload.filename or "document").name
            extension = Path(original_name).suffix.lower()
            if extension not in allowed_extensions:
                raise HTTPException(status_code=415, detail=f"Unsupported file type: {original_name}")
            content = await upload.read(25 * 1024 * 1024 + 1)
            if not content:
                raise HTTPException(status_code=422, detail=f"Empty file: {original_name}")
            if len(content) > 25 * 1024 * 1024:
                raise HTTPException(status_code=413, detail=f"File exceeds 25 MB: {original_name}")
            digest = hashlib.sha256(content).hexdigest()
            if digest in seen_digests:
                continue
            seen_digests.add(digest)
            destination = claim_dir / f"{digest[:16]}_{original_name}"
            destination.write_bytes(content)
            saved_paths.append(destination)
            source_paths.append(str(destination))
            db.add(StoredDocument(
                claim_id=claim_id,
                source_url=str(destination),
                stored_path=str(destination),
                sha256=digest,
                visual_hash=difference_hash(content) if extension in {".jpg", ".jpeg", ".png"} else None,
                byte_size=len(content),
            ))

        db.add(ClaimJob(
            claim_id=claim_id,
            policy_number=policy_number,
            status="queued",
            progress_stage="queued",
            progress_percent=0,
            progress_message="Waiting to process uploaded documents",
            network=network_value,
        ))
        db.commit()
    except Exception:
        db.rollback()
        for path in saved_paths:
            path.unlink(missing_ok=True)
        raise
    finally:
        db.close()

    try:
        process_claim_job.delay(claim_id, policy_number, source_paths, network_value)
    except Exception as exc:
        db = SessionLocal()
        try:
            job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one()
            job.status = "failed"
            job.error = f"Queue dispatch failed: {type(exc).__name__}"
            job.progress_stage = "queue_failed"
            job.progress_message = "Unable to enqueue claim for processing"
            db.commit()
        finally:
            db.close()
        raise HTTPException(status_code=503, detail="Claim processing queue unavailable") from exc

    return {"claim_id": claim_id, "status": "queued"}


def get_claim_status(claim_id: str) -> dict:
    db = SessionLocal()
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one_or_none()
        if job is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        return {
            "status": job.status,
            "result": job.result_json,
            "error": job.error,
            "progress": {
                "stage": job.progress_stage,
                "percent": job.progress_percent,
                "message": job.progress_message,
            },
            "extraction": job.extraction_json,
            "adjudication": job.adjudication_json,
        }
    finally:
        db.close()


@app.get("/api/eval/claims/{claim_id}/status", response_model=ClaimStatusResponse)
def eval_claim_status(claim_id: str) -> dict:
    return get_claim_status(claim_id)


@app.get("/api/claims/{claim_id}/status", response_model=ClaimStatusResponse, dependencies=[Depends(require_workbench_auth)])
def claim_status(claim_id: str) -> dict:
    return get_claim_status(claim_id)


@app.get("/api/claims", dependencies=[Depends(require_workbench_auth)])
def list_claims(limit: int = 50, status_filter: str | None = None) -> list[dict]:
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    db = SessionLocal()
    try:
        query = db.query(ClaimJob)
        if status_filter:
            query = query.filter(ClaimJob.status == status_filter)
        jobs = query.order_by(ClaimJob.created_at.desc()).limit(limit).all()
        return [{
            "claim_id": job.claim_id,
            "policy_number": job.policy_number,
            "status": job.status,
            "network": job.network,
            "result": job.result_json,
            "progress": {
                "stage": job.progress_stage,
                "percent": job.progress_percent,
                "message": job.progress_message,
            },
            "created_at": job.created_at,
            "updated_at": job.updated_at,
        } for job in jobs]
    finally:
        db.close()


@app.get("/api/claims/{claim_id}", dependencies=[Depends(require_workbench_auth)])
def claim_detail(claim_id: str) -> dict:
    db = SessionLocal()
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one_or_none()
        if job is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        events = db.query(AuditEvent).filter(AuditEvent.claim_id == claim_id).order_by(AuditEvent.id).all()
        return {
            "claim_id": job.claim_id,
            "policy_number": job.policy_number,
            "status": job.status,
            "network": job.network,
            "result": job.result_json,
            "extraction": job.extraction_json,
            "adjudication": job.adjudication_json,
            "officer_action": job.officer_action_json,
            "soap_submission": job.soap_submission_json,
            "progress": {
                "stage": job.progress_stage,
                "percent": job.progress_percent,
                "message": job.progress_message,
            },
            "audit": [{
                "action": event.action,
                "previous_value": event.previous_value,
                "new_value": event.new_value,
                "reason": event.reason,
                "performed_by": event.performed_by,
                "created_at": event.created_at,
            } for event in events],
            "documents": [_document_summary(doc) for doc in db.query(StoredDocument)
                          .filter(StoredDocument.claim_id == claim_id).all()],
        }
    finally:
        db.close()


@app.patch("/api/claims/{claim_id}/network")
def update_claim_network(claim_id: str, payload: NetworkStatusUpdate,
                         actor: str = Depends(require_workbench_auth)) -> dict:
    db = SessionLocal()
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).with_for_update().one_or_none()
        if job is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        retrying_failed_confirmation = (
            job.network is not None
            and job.status == "failed"
            and not job.officer_action_json
            and not job.soap_submission_json
        )
        if (job.network is not None and not retrying_failed_confirmation) or job.status not in {"ready", "failed"} or job.officer_action_json or job.soap_submission_json:
            raise HTTPException(status_code=409, detail="Network status can only be set once before an officer or core action")
        if retrying_failed_confirmation and payload.network != job.network:
            raise HTTPException(status_code=409, detail="A failed network reprocessing retry must use the previously confirmed status")
        documents = db.query(StoredDocument).filter(StoredDocument.claim_id == claim_id).all()
        if not documents:
            raise HTTPException(status_code=409, detail="Claim has no stored documents to reprocess")
        paths = [document.stored_path for document in documents]
        policy_number = job.policy_number
        job.network = payload.network
        job.status = "queued"
        job.result_json = None
        job.adjudication_json = None
        job.error = None
        job.progress_stage = "queued"
        job.progress_percent = 0
        job.progress_message = "Reprocessing with confirmed hospital network status"
        db.add(AuditEvent(claim_id=claim_id,
                  action="network_status_reprocess_retry" if retrying_failed_confirmation else "network_status_set",
                  previous_value={"network": job.network if retrying_failed_confirmation else None},
                          new_value={"network": payload.network}, reason=payload.reason, performed_by=actor))
        db.commit()
    finally:
        db.close()
    try:
        process_claim_job.delay(claim_id, policy_number, paths, payload.network)
    except Exception as exc:
        db = SessionLocal()
        try:
            job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one()
            job.status = "failed"
            job.error = f"Queue dispatch failed: {type(exc).__name__}"
            job.progress_stage = "queue_failed"
            db.commit()
        finally:
            db.close()
        raise HTTPException(status_code=503, detail="Claim processing queue unavailable") from exc
    return {"claim_id": claim_id, "status": "queued", "network": payload.network}


@app.post("/api/claims/{claim_id}/actions")
def record_officer_action(
    claim_id: str,
    payload: OfficerActionRequest,
    actor: str = Depends(require_workbench_auth),
) -> dict:
    db = SessionLocal()
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).with_for_update().one_or_none()
        if job is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        if job.status != "ready" or not job.result_json:
            raise HTTPException(status_code=409, detail="Claim must be ready before an officer action")

        recommended = job.result_json
        admission_raw = (recommended.get("fields") or {}).get("admission_date")
        try:
            admission = date.fromisoformat(admission_raw) if admission_raw else None
        except (TypeError, ValueError):
            admission = None
        if admission is not None and admission >= RULES_EFFECTIVE_DATE and job.network is None:
            raise HTTPException(
                status_code=409,
                detail="Confirm hospital network status and wait for claim reprocessing before an officer action",
            )
        if payload.action == "override":
            if payload.decision is None or payload.payable_amount is None:
                raise HTTPException(status_code=422, detail="Override requires decision and payable_amount")
            final_decision = payload.decision
            final_amount = payload.payable_amount
            billed_total = Decimal(str((recommended.get("fields") or {}).get("total_billed") or 0))
            if billed_total > 0 and final_amount > billed_total:
                raise HTTPException(status_code=422, detail="Override payable_amount cannot exceed total_billed")
            if final_decision == "approve" and billed_total > 0 and final_amount != billed_total:
                raise HTTPException(status_code=422, detail="Approve requires payable_amount equal to total_billed")
            if final_decision == "reject" and final_amount != 0:
                raise HTTPException(status_code=422, detail="Reject requires payable_amount of zero")
            if final_decision == "query" and final_amount != 0:
                raise HTTPException(status_code=422, detail="Query requires payable_amount of zero")
            if final_decision == "partial" and billed_total > 0 and final_amount >= billed_total:
                raise HTTPException(status_code=422, detail="Partial requires payable_amount below total_billed")
        elif payload.action == "approve":
            if recommended["decision"] == "query":
                raise HTTPException(status_code=409, detail="A query recommendation must be resolved with an override")
            final_decision = recommended["decision"]
            final_amount = recommended["payable_amount"]
        elif payload.action == "reject":
            final_decision = "reject"
            final_amount = "0.00"
        else:
            final_decision = "query"
            final_amount = "0.00"

        previous = job.officer_action_json or {
            "decision": recommended["decision"],
            "payable_amount": str(recommended["payable_amount"]),
        }
        action_value = {
            "action": payload.action,
            "decision": final_decision,
            "payable_amount": str(final_amount),
            "reason": payload.reason,
            "performed_by": actor,
        }
        request_seed = "|".join((claim_id, final_decision, str(final_amount)))
        request_id = hashlib.sha256(request_seed.encode("utf-8")).hexdigest()
        prior_submission = job.soap_submission_json or {}
        same_request = prior_submission.get("request_id") == request_id
        if same_request and prior_submission.get("status") == "submitted":
            return {
                "claim_id": claim_id,
                "officer_action": job.officer_action_json,
                "soap_submission": prior_submission,
            }

        job.officer_action_json = action_value
        job.soap_submission_json = {
            "request_id": request_id,
            "status": "pending",
            "core_status": None,
            "reference_number": None,
            "payable_amount": None,
            "error": None,
        }
        db.add(AuditEvent(
            claim_id=claim_id,
            action=payload.action,
            previous_value=previous,
            new_value=action_value,
            reason=payload.reason,
            performed_by=actor,
        ))
        db.commit()
        policy_number = job.policy_number
    finally:
        db.close()

    current_settings = get_settings()
    if not current_settings.soap_username or not current_settings.soap_password:
        submission = {"request_id": request_id, "status": "unavailable", "error": "SOAP credentials are not configured"}
    else:
        adapter = SoapAdapter(
            endpoint=current_settings.soap_endpoint,
            username=current_settings.soap_username,
            password=current_settings.soap_password,
        )
        try:
            if same_request and prior_submission.get("status") in {"pending", "needs_reconciliation"}:
                reconciled = adapter.get_claim_status(claim_id)
                if reconciled.status.upper() not in {"", "UNKNOWN", "NOT_FOUND", "PENDING"}:
                    submission = {
                        "request_id": request_id,
                        "status": "submitted",
                        "core_status": reconciled.status,
                        "reference_number": reconciled.reference_number,
                        "payable_amount": str(reconciled.payable_amount) if reconciled.payable_amount is not None else None,
                        "reconciled": True,
                    }
                else:
                    receipt = adapter.submit_claim_decision(
                        claim_id, final_decision, Decimal(str(final_amount)), payload.reason, request_id=request_id
                    )
                    submission = {
                        "request_id": request_id,
                        "status": "submitted",
                        "core_status": receipt.status,
                        "reference_number": receipt.reference_number,
                        "payable_amount": str(receipt.payable_amount) if receipt.payable_amount is not None else None,
                        "reconciled": False,
                    }
            else:
                receipt = adapter.submit_claim_decision(
                    claim_id, final_decision, Decimal(str(final_amount)), payload.reason, request_id=request_id
                )
                submission = {
                    "request_id": request_id,
                    "status": "submitted",
                    "core_status": receipt.status,
                    "reference_number": receipt.reference_number,
                    "payable_amount": str(receipt.payable_amount) if receipt.payable_amount is not None else None,
                    "reconciled": False,
                }
        except Exception as exc:
            submission = {
                "request_id": request_id,
                "status": "needs_reconciliation",
                "error": type(exc).__name__,
            }

    db = SessionLocal()
    try:
        job = db.query(ClaimJob).filter(ClaimJob.claim_id == claim_id).one()
        job.soap_submission_json = submission
        db.commit()
    finally:
        db.close()
    return {"claim_id": claim_id, "officer_action": action_value, "soap_submission": submission}


@app.get("/workbench", include_in_schema=False)
def workbench_page() -> FileResponse:
    return FileResponse(Path(__file__).resolve().parents[2] / "frontend" / "workbench.html")


@app.get("/api/claims/{claim_id}/documents", dependencies=[Depends(require_workbench_auth)])
def list_claim_documents(claim_id: str) -> list[dict]:
    db = SessionLocal()
    try:
        if db.query(ClaimJob.id).filter(ClaimJob.claim_id == claim_id).first() is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        documents = db.query(StoredDocument).filter(StoredDocument.claim_id == claim_id).all()
        return [_document_summary(doc) for doc in documents]
    finally:
        db.close()


@app.get("/api/claims/{claim_id}/documents/{filename}", dependencies=[Depends(require_workbench_auth)])
def get_claim_document(claim_id: str, filename: str) -> FileResponse:
    db = SessionLocal()
    try:
        document = db.query(StoredDocument).filter(
            StoredDocument.claim_id == claim_id,
            StoredDocument.stored_path.endswith("/" + filename),
        ).one_or_none()
        if document is None:
            # Stored paths may use Windows separators in local development.
            document = next((entry for entry in db.query(StoredDocument).filter(
                StoredDocument.claim_id == claim_id
            ).all() if Path(entry.stored_path).name == filename), None)
        if document is None:
            raise HTTPException(status_code=404, detail="Document not found")
        root = Path(get_settings().storage_root).resolve()
        target = Path(document.stored_path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise HTTPException(status_code=404, detail="Document not found")
        return FileResponse(target, filename=filename, content_disposition_type="inline")
    finally:
        db.close()


@app.get("/api/metrics", dependencies=[Depends(require_workbench_auth)])
def workbench_metrics() -> dict:
    db = SessionLocal()
    try:
        jobs = db.query(ClaimJob).all()
        by_status: dict[str, int] = {}
        turnaround_seconds = []
        for job in jobs:
            by_status[job.status] = by_status.get(job.status, 0) + 1
            if job.status == "ready" and job.updated_at and job.created_at:
                seconds = (job.updated_at - job.created_at).total_seconds()
                if seconds >= 0:
                    turnaround_seconds.append(seconds)
        return {
            "total_claims": len(jobs),
            "by_status": by_status,
            "ready_claims": len(turnaround_seconds),
            "average_turnaround_seconds": round(mean(turnaround_seconds), 2) if turnaround_seconds else None,
        }
    finally:
        db.close()
