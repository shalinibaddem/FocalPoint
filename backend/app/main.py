from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, status

from backend.app.config import get_settings
from backend.app.database import SessionLocal, init_db
from backend.app.db_models import ClaimJob
from backend.app.models import (
    ClaimDocument,
    ClaimStatusResponse,
    EvalSubmitResponse,
    HealthResponse,
    ReadinessResponse,
)
from backend.app.worker import process_claim_job

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.5.0")


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health", response_model=HealthResponse)
def health() -> dict:
    return {"status": "ok"}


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
            job = ClaimJob(claim_id=payload.claim_id, policy_number=payload.policy_number, status="queued")
            db.add(job)
        else:
            job.policy_number = payload.policy_number
            job.status = "queued"
            job.result_json = None
            job.extraction_json = None
            job.error = None
        job.progress_stage = "queued"
        job.progress_percent = 0
        job.progress_message = "Waiting to process"
        db.commit()
    finally:
        db.close()

    try:
        process_claim_job.delay(payload.claim_id, payload.policy_number, payload.files)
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
        }
    finally:
        db.close()


@app.get("/api/eval/claims/{claim_id}/status", response_model=ClaimStatusResponse)
def eval_claim_status(claim_id: str) -> dict:
    return get_claim_status(claim_id)


@app.get("/api/claims/{claim_id}/status", response_model=ClaimStatusResponse)
def claim_status(claim_id: str) -> dict:
    return get_claim_status(claim_id)
