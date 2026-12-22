from fastapi.testclient import TestClient
from decimal import Decimal
import pytest
from pydantic import ValidationError

from backend.app.main import app
from backend.app.models import (
    ClaimResult,
    ExtractedFieldEvidence,
    ExtractedLineItem,
    PageExtraction,
    ProcessingProgress,
    SourceReference,
)


def test_health_and_eval_status_contract(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("backend.app.main.settings.storage_root", str(tmp_path))
    dispatched: list[tuple[str, str, list[str]]] = []
    monkeypatch.setattr(
        "backend.app.main.process_claim_job.delay",
        lambda claim_id, policy_number, files: dispatched.append((claim_id, policy_number, files)),
    )

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}

        submit = client.post("/api/eval/claims", json={
            "claim_id": "CLM_TEST_001",
            "policy_number": "STH2400074",
            "files": [],
            "network": True,
        })
        assert submit.status_code == 200
        assert dispatched == [("CLM_TEST_001", "STH2400074", [])]
        body = submit.json()
        assert body["status_url"] == "/api/eval/claims/CLM_TEST_001/status"

        status = client.get(body["status_url"])
        assert status.status_code == 200
        payload = status.json()
        assert payload["status"] in {"queued", "processing", "ready", "failed"}
        if payload["status"] == "ready":
            assert {"decision", "payable_amount", "fields", "fraud_flags"} <= set(payload["result"])


def test_queue_dispatch_failure_sets_failed_status(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("backend.app.main.settings.storage_root", str(tmp_path))

    def fail_dispatch(*_args, **_kwargs):
        raise RuntimeError("broker unavailable")

    monkeypatch.setattr("backend.app.main.process_claim_job.delay", fail_dispatch)
    with TestClient(app) as client:
        response = client.post("/api/eval/claims", json={
            "claim_id": "CLM_QUEUE_FAIL",
            "policy_number": "STH2400074",
            "files": [],
        })
        assert response.status_code == 503
        payload = client.get("/api/eval/claims/CLM_QUEUE_FAIL/status").json()
        assert payload["status"] == "failed"
        assert payload["progress"]["stage"] == "queue_failed"


def test_extraction_evidence_and_progress_contracts() -> None:
    source = SourceReference(source_file="bill.pdf", page=2, bounding_box=(1, 2, 3, 4))
    page = PageExtraction(source_file="bill.pdf", page=2, document_type="bill")
    field = ExtractedFieldEvidence(
        field="total_billed", value=Decimal("123.45"), confidence=0.98, source=source
    )
    line_item = ExtractedLineItem(description="Room charges", amount=Decimal("123.45"), source=source)
    progress = ProcessingProgress(stage="ocr", percent=40, message="Reading page 2")

    assert page.document_type == "bill"
    assert field.source.page == line_item.source.page == 2
    assert progress.percent == 40
    with pytest.raises(ValidationError):
        ProcessingProgress(stage="ocr", percent=101)


def test_claim_result_keeps_evaluator_field_shape() -> None:
    result = ClaimResult(
        decision="partial",
        payable_amount=Decimal("100.00"),
        fields={"patient_name": "Test Patient", "total_billed": Decimal("120.00")},
        fraud_flags=["total_mismatch"],
    )

    payload = result.model_dump(mode="json")
    assert set(payload) == {"decision", "payable_amount", "fields", "fraud_flags"}
    assert set(payload["fields"]) == {
        "patient_name", "admission_date", "discharge_date", "diagnosis", "total_billed"
    }


def test_ready_status_returns_full_evaluator_result_shape(monkeypatch) -> None:
    monkeypatch.setattr("backend.app.main.get_claim_status", lambda _claim_id: {
        "status": "ready",
        "result": {
            "decision": "partial",
            "payable_amount": "100.00",
            "fields": {
                "patient_name": "Test Patient",
                "admission_date": "2026-01-01",
                "discharge_date": "2026-01-02",
                "diagnosis": "Example condition",
                "total_billed": "120.00",
            },
            "fraud_flags": [],
        },
    })

    with TestClient(app) as client:
        response = client.get("/api/eval/claims/CLM_TEST_READY/status")

    assert response.status_code == 200
    result = response.json()["result"]
    assert set(result) == {"decision", "payable_amount", "fields", "fraud_flags"}
    assert set(result["fields"]) == {
        "patient_name", "admission_date", "discharge_date", "diagnosis", "total_billed"
    }
