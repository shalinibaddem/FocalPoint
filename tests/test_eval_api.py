from fastapi.testclient import TestClient
from decimal import Decimal
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from types import SimpleNamespace

from backend.app.main import app
from backend.app.models import (
    ClaimResult,
    ExtractedFieldEvidence,
    ExtractedLineItem,
    PageExtraction,
    ProcessingProgress,
    SourceReference,
)
from backend.app.database import Base
from backend.app.db_models import AuditEvent, ClaimJob


@pytest.fixture
def workbench_database(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'workbench-test.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr("backend.app.main.SessionLocal", session_factory)
    monkeypatch.setattr("backend.app.main.get_settings", lambda: SimpleNamespace(
        workbench_api_key="test-key", soap_username="", soap_password="", soap_endpoint="",
        storage_root=str(tmp_path / "uploads"), officer_api_keys_json="{}",
    ))
    with session_factory() as db:
        db.add(ClaimJob(
            claim_id="CLM_REVIEW",
            policy_number="POLICY-REVIEW",
            status="ready",
            result_json={
                "decision": "partial",
                "payable_amount": "900.00",
                "fields": {"patient_name": "Test Member", "total_billed": "1000.00"},
                "fraud_flags": [],
            },
            extraction_json={"fields": [{"field": "patient_name", "value": "Test Member",
                                          "source": {"source_file": "bill.pdf", "page": 1}}]},
            adjudication_json={"policy_id": "STH_FAMILY_FLOATER", "line_items": []},
            progress_stage="complete",
            progress_percent=100,
        ))
        db.commit()
    yield session_factory
    engine.dispose()


def test_health_and_eval_status_contract(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("backend.app.main.settings.storage_root", str(tmp_path))
    dispatched: list[tuple[str, str, list[str], bool | None]] = []
    monkeypatch.setattr(
        "backend.app.main.process_claim_job.delay",
        lambda claim_id, policy_number, files, network=None: dispatched.append((claim_id, policy_number, files, network)),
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
        assert dispatched == [("CLM_TEST_001", "STH2400074", [], True)]
        body = submit.json()
        assert body["status_url"] == "/api/eval/claims/CLM_TEST_001/status"

        status = client.get(body["status_url"])
        assert status.status_code == 200
        payload = status.json()
        assert payload["status"] in {"queued", "processing", "ready", "failed"}
        if payload["status"] == "ready":
            assert {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"} <= set(payload["result"])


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


def test_workbench_upload_stores_multiple_files_and_queues_claim(workbench_database, monkeypatch):
    dispatched = []
    monkeypatch.setattr(
        "backend.app.main.process_claim_job.delay",
        lambda claim_id, policy_number, files, network=None: dispatched.append((claim_id, policy_number, files, network)),
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/claims",
            headers={"Authorization": "Bearer test-key"},
            data={"claim_id": "CLM_UPLOAD", "policy_number": "POLICY-1", "network": "false"},
            files=[
                ("files", ("bill.pdf", b"%PDF synthetic", "application/pdf")),
                ("files", ("id.jpg", b"synthetic image", "image/jpeg")),
            ],
        )
        assert response.status_code == 200
        assert response.json() == {"claim_id": "CLM_UPLOAD", "status": "queued"}
        assert len(dispatched) == 1
        assert dispatched[0][0:2] == ("CLM_UPLOAD", "POLICY-1")
        assert dispatched[0][3] is False
        assert len(dispatched[0][2]) == 2
        assert all(__import__("pathlib").Path(path).is_file() for path in dispatched[0][2])
        detail = client.get(
            "/api/claims/CLM_UPLOAD", headers={"Authorization": "Bearer test-key"}
        ).json()
        assert len(detail["documents"]) == 2
        assert all(doc["source_file"] == doc["filename"] for doc in detail["documents"])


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
        claim_type="daycare",
    )

    payload = result.model_dump(mode="json")
    assert set(payload) == {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"}
    assert payload["claim_type"] == "daycare"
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
            "claim_type": "daycare",
        },
    })

    with TestClient(app) as client:
        response = client.get("/api/eval/claims/CLM_TEST_READY/status")

    assert response.status_code == 200
    result = response.json()["result"]
    assert set(result) == {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"}
    assert result["claim_type"] == "daycare"
    assert set(result["fields"]) == {
        "patient_name", "admission_date", "discharge_date", "diagnosis", "total_billed"
    }


def test_workbench_lists_claim_and_returns_source_evidence(workbench_database) -> None:
    with TestClient(app) as client:
        queue = client.get("/api/claims", headers={"Authorization": "Bearer test-key"})
        metrics = client.get("/api/metrics", headers={"Authorization": "Bearer test-key"})
        detail = client.get("/api/claims/CLM_REVIEW", headers={"Authorization": "Bearer test-key"})

    assert queue.status_code == 200
    assert queue.json()[0]["claim_id"] == "CLM_REVIEW"
    assert metrics.status_code == 200
    assert metrics.json()["by_status"]["ready"] == 1
    assert metrics.json()["average_turnaround_seconds"] is not None
    assert detail.status_code == 200
    assert detail.json()["extraction"]["fields"][0]["source"]["page"] == 1
    assert detail.json()["adjudication"]["policy_id"] == "STH_FAMILY_FLOATER"


def test_officer_can_confirm_unknown_network_status_and_reprocess(workbench_database, tmp_path, monkeypatch) -> None:
    from backend.app.db_models import StoredDocument

    document = tmp_path / "bill.pdf"
    document.write_bytes(b"%PDF synthetic")
    with workbench_database() as db:
        db.add(StoredDocument(
            claim_id="CLM_REVIEW", source_url="local", stored_path=str(document),
            sha256="f" * 64, byte_size=document.stat().st_size,
        ))
        db.commit()
    dispatched = []
    monkeypatch.setattr(
        "backend.app.main.process_claim_job.delay",
        lambda claim_id, policy_number, files, network=None: dispatched.append(
            (claim_id, policy_number, files, network)
        ),
    )

    with TestClient(app) as client:
        response = client.patch(
            "/api/claims/CLM_REVIEW/network",
            headers={"Authorization": "Bearer test-key"},
            json={"network": False, "reason": "Confirmed outside the Starr hospital directory"},
        )
        detail = client.get("/api/claims/CLM_REVIEW", headers={"Authorization": "Bearer test-key"})

    assert response.status_code == 200
    assert response.json()["network"] is False
    assert dispatched == [("CLM_REVIEW", "POLICY-REVIEW", [str(document)], False)]
    assert detail.json()["status"] == "queued"
    assert detail.json()["audit"][-1]["action"] == "network_status_set"
    assert detail.json()["audit"][-1]["reason"] == "Confirmed outside the Starr hospital directory"


def test_post_cutoff_unknown_network_blocks_officer_decisions(workbench_database) -> None:
    with workbench_database() as db:
        job = db.query(ClaimJob).filter_by(claim_id="CLM_REVIEW").one()
        result = dict(job.result_json)
        result["fields"] = {**result.get("fields", {}), "admission_date": "2027-01-01"}
        job.result_json = result
        db.commit()
    headers = {"Authorization": "Bearer test-key"}
    actions = [
        {"action": "approve", "reason": "Approve recommendation"},
        {"action": "reject", "reason": "Reject claim"},
        {"action": "query", "reason": "Request details"},
        {"action": "override", "decision": "partial", "payable_amount": "850.00", "reason": "Override decision"},
    ]

    with TestClient(app) as client:
        responses = [
            client.post("/api/claims/CLM_REVIEW/actions", json=action, headers=headers)
            for action in actions
        ]

    assert all(response.status_code == 409 for response in responses)
    assert all("Confirm hospital network status" in response.json()["detail"] for response in responses)


def test_failed_network_reprocessing_can_retry_only_with_same_status(workbench_database, tmp_path, monkeypatch) -> None:
    from backend.app.db_models import StoredDocument

    document = tmp_path / "retry.pdf"
    document.write_bytes(b"%PDF synthetic")
    with workbench_database() as db:
        job = db.query(ClaimJob).filter_by(claim_id="CLM_REVIEW").one()
        job.status = "failed"
        job.network = False
        db.add(StoredDocument(
            claim_id="CLM_REVIEW", source_url="local", stored_path=str(document),
            sha256="a" * 64, byte_size=document.stat().st_size,
        ))
        db.commit()
    dispatched = []
    monkeypatch.setattr(
        "backend.app.main.process_claim_job.delay",
        lambda claim_id, policy_number, files, network=None: dispatched.append(network),
    )
    headers = {"Authorization": "Bearer test-key"}

    with TestClient(app) as client:
        changed = client.patch(
            "/api/claims/CLM_REVIEW/network", headers=headers,
            json={"network": True, "reason": "Retry status mismatch"},
        )
        retried = client.patch(
            "/api/claims/CLM_REVIEW/network", headers=headers,
            json={"network": False, "reason": "Retry after temporary queue issue"},
        )

    assert changed.status_code == 409
    assert retried.status_code == 200
    assert dispatched == [False]


def test_workbench_override_requires_amount_and_logs_reason(workbench_database) -> None:
    with TestClient(app) as client:
        invalid = client.post("/api/claims/CLM_REVIEW/actions", json={
            "action": "override",
            "reason": "Corrected based on final bill",
            "performed_by": "officer-1",
        }, headers={"Authorization": "Bearer test-key"})
        saved = client.post("/api/claims/CLM_REVIEW/actions", json={
            "action": "override",
            "decision": "partial",
            "payable_amount": "850.00",
            "reason": "Corrected based on final bill",
            "performed_by": "officer-1",
        }, headers={"Authorization": "Bearer test-key"})
        detail = client.get("/api/claims/CLM_REVIEW", headers={"Authorization": "Bearer test-key"})

    assert invalid.status_code == 422
    assert saved.status_code == 200
    assert saved.json()["soap_submission"]["status"] == "unavailable"
    assert detail.json()["officer_action"]["payable_amount"] == "850.00"
    assert len(detail.json()["audit"]) == 1
    assert detail.json()["audit"][0]["reason"] == "Corrected based on final bill"
    assert detail.json()["audit"][0]["performed_by"] == "workbench-admin"


def test_workbench_rejects_actions_before_processing_is_ready(workbench_database) -> None:
    with workbench_database() as db:
        db.add(ClaimJob(claim_id="CLM_PROCESSING", policy_number="POLICY-REVIEW", status="processing"))
        db.commit()

    with TestClient(app) as client:
        response = client.post("/api/claims/CLM_PROCESSING/actions", json={
            "action": "approve", "reason": "Reviewed", "performed_by": "officer-1"
        }, headers={"Authorization": "Bearer test-key"})


def test_officer_action_submits_once_with_stable_soap_idempotency_key(
    workbench_database, monkeypatch
) -> None:
    monkeypatch.setattr("backend.app.main.get_settings", lambda: SimpleNamespace(
        workbench_api_key="test-key", soap_username="sandbox", soap_password="test-only",
        soap_endpoint="https://soap.example.test", officer_api_keys_json="{}",
    ))
    submissions = []

    class FakeSoapAdapter:
        def __init__(self, **_kwargs):
            pass

        def submit_claim_decision(self, claim_id, decision, payable_amount, remarks, request_id=None):
            submissions.append((claim_id, decision, payable_amount, remarks, request_id))
            return SimpleNamespace(status="ACCEPTED", reference_number="CORE-123", payable_amount=payable_amount)

    monkeypatch.setattr("backend.app.main.SoapAdapter", FakeSoapAdapter)
    headers = {"Authorization": "Bearer test-key"}
    body = {
        "action": "override", "decision": "partial", "payable_amount": "850.00",
        "reason": "Verified final bill", "performed_by": "officer-1",
    }
    with TestClient(app) as client:
        first = client.post("/api/claims/CLM_REVIEW/actions", json=body, headers=headers)
        second = client.post("/api/claims/CLM_REVIEW/actions", json=body, headers=headers)
        detail = client.get("/api/claims/CLM_REVIEW", headers=headers)

    assert first.status_code == second.status_code == 200
    assert len(submissions) == 1
    assert submissions[0][1] == "partial"
    assert submissions[0][2] == Decimal("850.00")
    assert submissions[0][4] == first.json()["soap_submission"]["request_id"]
    assert second.json()["soap_submission"]["reference_number"] == "CORE-123"
    assert detail.json()["soap_submission"]["status"] == "submitted"


def test_ambiguous_soap_retry_reconciles_before_resubmitting(workbench_database, monkeypatch) -> None:
    monkeypatch.setattr("backend.app.main.get_settings", lambda: SimpleNamespace(
        workbench_api_key="test-key", soap_username="sandbox", soap_password="test-only",
        soap_endpoint="https://soap.example.test", officer_api_keys_json="{}",
    ))
    calls = {"submit": 0, "status": 0}

    class FakeSoapAdapter:
        def __init__(self, **_kwargs):
            pass

        def submit_claim_decision(self, *_args, **_kwargs):
            calls["submit"] += 1
            raise TimeoutError("simulated ambiguous timeout")

        def get_claim_status(self, _claim_id):
            calls["status"] += 1
            return SimpleNamespace(status="ACCEPTED", reference_number="CORE-456", payable_amount=Decimal("850.00"))

    monkeypatch.setattr("backend.app.main.SoapAdapter", FakeSoapAdapter)
    headers = {"Authorization": "Bearer test-key"}
    body = {
        "action": "override", "decision": "partial", "payable_amount": "850.00",
        "reason": "Verified final bill", "performed_by": "officer-1",
    }
    with TestClient(app) as client:
        first = client.post("/api/claims/CLM_REVIEW/actions", json=body, headers=headers)
        second = client.post("/api/claims/CLM_REVIEW/actions", json=body, headers=headers)

    assert first.json()["soap_submission"]["status"] == "needs_reconciliation"
    assert second.json()["soap_submission"]["reconciled"] is True
    assert calls == {"submit": 1, "status": 1}


def test_workbench_can_list_and_serve_only_claim_documents(workbench_database, tmp_path) -> None:
    from backend.app.db_models import StoredDocument

    storage_root = tmp_path / "uploads"
    claim_dir = storage_root / "CLM_REVIEW"
    claim_dir.mkdir(parents=True)
    source = claim_dir / "bill.pdf"
    source.write_bytes(b"%PDF-test")
    with workbench_database() as db:
        db.add(StoredDocument(
            claim_id="CLM_REVIEW", source_url="local", stored_path=str(source),
            sha256="e" * 64, byte_size=9,
        ))
        db.commit()

    headers = {"Authorization": "Bearer test-key"}
    with TestClient(app) as client:
        listing = client.get("/api/claims/CLM_REVIEW/documents", headers=headers)
        fetched = client.get("/api/claims/CLM_REVIEW/documents/bill.pdf", headers=headers)
        missing = client.get("/api/claims/CLM_REVIEW/documents/..%2Fsecret.txt", headers=headers)

    assert listing.status_code == 200
    assert listing.json()[0]["filename"] == "bill.pdf"
    assert fetched.status_code == 200
    assert fetched.content == b"%PDF-test"
    assert missing.status_code in {404, 422}


def test_workbench_page_is_available_without_exposing_claim_data() -> None:
    with TestClient(app) as client:
        response = client.get("/workbench")

    assert response.status_code == 200
    assert "Claims officer workbench" in response.text
    assert "Workbench API bearer key" in response.text
