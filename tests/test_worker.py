import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from types import SimpleNamespace
from decimal import Decimal

from backend.app.celery_app import celery_app
from backend.app.database import Base
from backend.app.db_models import AuditEvent, ClaimJob
from backend.app.worker import _is_transient_error, process_claim_job
from backend.integrations.soap_adapter import Policy, SoapCoreError


@pytest.fixture
def worker_database(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'worker-test.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr("backend.app.worker.SessionLocal", session_factory)
    yield session_factory
    engine.dispose()


def _extraction_result():
    return {
        "decision": "approve",
        "payable_amount": Decimal("100.00"),
        "fields": {
            "patient_name": "Test Member",
            "admission_date": "2026-01-01",
            "discharge_date": "2026-01-02",
            "diagnosis": "Fever",
            "total_billed": Decimal("100.00"),
        },
        "fraud_flags": [],
        "fraud_evidence": [],
        "extraction": {
            "pages": [],
            "fields": [],
            "line_items": [{
                "description": "Medicines",
                "amount": Decimal("100.00"),
                "source": {"source_file": "bill.pdf", "page": 1},
            }],
        },
        "_page_texts": ["Bill total 100"],
    }


def _policy() -> Policy:
    return Policy(
        policy_number="POLICY-1",
        plan="FAMILY",
        member_name="Test Member",
        age=45,
        gender="F",
        date_of_birth="1981-01-01",
        sum_insured=Decimal("500000"),
        first_policy_start_date="2022-01-01",
    )


def test_claim_worker_task_is_registered() -> None:
    assert process_claim_job.name in celery_app.tasks


def test_worker_retries_transient_but_not_client_http_errors() -> None:
    request = httpx.Request("GET", "https://example.test/claim.pdf")
    server_error = httpx.HTTPStatusError(
        "upstream unavailable",
        request=request,
        response=httpx.Response(503, request=request),
    )
    client_error = httpx.HTTPStatusError(
        "not found",
        request=request,
        response=httpx.Response(404, request=request),
    )

    assert _is_transient_error(httpx.ConnectError("connection reset"))
    assert _is_transient_error(server_error)
    assert not _is_transient_error(client_error)
    assert not _is_transient_error(ValueError("invalid document input"))


def test_worker_uses_core_plan_persists_adjudication_and_preserves_result_contract(
    tmp_path, monkeypatch, worker_database
) -> None:
    monkeypatch.setattr("backend.app.worker.get_settings", lambda: SimpleNamespace(
        storage_root=str(tmp_path / "uploads"),
        soap_username="sandbox",
        soap_password="test-only",
        soap_endpoint="https://soap.example.test",
        infrastructure_cost_inr_per_hour="",
    ))
    monkeypatch.setattr("backend.app.worker.SecureFileStorage.store_url", lambda *_args: (
        tmp_path / "bill.pdf", "a" * 64, 10
    ))
    monkeypatch.setattr("backend.app.worker.extract_from_paths", lambda *_args, **_kwargs: _extraction_result())
    policy_calls = []

    class FakeSoapAdapter:
        def __init__(self, **_kwargs):
            pass

        def get_policy(self, policy_number):
            policy_calls.append(policy_number)
            return _policy()

    monkeypatch.setattr("backend.app.worker.SoapAdapter", FakeSoapAdapter)
    monkeypatch.setattr("backend.app.worker.adjudicate_claim", lambda **kwargs: {
        "status": "complete",
        "decision": "partial",
        "payable_amount": Decimal("90.00"),
        "policy_id": "STH_FAMILY_FLOATER",
        "review_reasons": [],
        "line_items": kwargs["line_items"],
    })
    with worker_database() as db:
        db.add(ClaimJob(claim_id="CLM_WORKER", policy_number="POLICY-1"))
        db.commit()

    result = process_claim_job.run("CLM_WORKER", "POLICY-1", ["https://files.test/bill.pdf"])

    assert policy_calls == ["POLICY-1"]
    assert result["decision"] == "partial"
    assert result["payable_amount"] == Decimal("90.00")
    assert set(result) == {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"}
    with worker_database() as db:
        job = db.query(ClaimJob).filter_by(claim_id="CLM_WORKER").one()
        assert job.status == "ready"
        assert job.result_json["decision"] == "partial"
        assert set(job.result_json) == {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"}
        assert job.adjudication_json["policy_id"] == "STH_FAMILY_FLOATER"
        assert job.adjudication_json["processing_metrics"]["total_worker_seconds"] >= 0
        assert job.adjudication_json["processing_metrics"]["model_inference_cost_inr"] == "0.00"
        event = db.query(AuditEvent).filter_by(claim_id="CLM_WORKER").one()
        assert event.action == "automated_recommendation"
        assert event.new_value["decision"] == "partial"
        assert event.performed_by == "claims-copilot"


def test_worker_without_soap_configuration_returns_query_with_contract_unchanged(
    tmp_path, monkeypatch, worker_database
) -> None:
    monkeypatch.setattr("backend.app.worker.get_settings", lambda: SimpleNamespace(
        storage_root=str(tmp_path / "uploads"), soap_username="", soap_password="",
        infrastructure_cost_inr_per_hour="",
    ))
    monkeypatch.setattr("backend.app.worker.SecureFileStorage.store_url", lambda *_args: (
        tmp_path / "bill.pdf", "b" * 64, 10
    ))
    monkeypatch.setattr("backend.app.worker.extract_from_paths", lambda *_args, **_kwargs: _extraction_result())
    with worker_database() as db:
        db.add(ClaimJob(claim_id="CLM_NO_SOAP", policy_number="POLICY-1"))
        db.commit()

    result = process_claim_job.run("CLM_NO_SOAP", "POLICY-1", ["https://files.test/bill.pdf"])

    assert result["decision"] == "query"
    assert result["payable_amount"] == Decimal("0.00")
    assert set(result) == {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"}
    with worker_database() as db:
        job = db.query(ClaimJob).filter_by(claim_id="CLM_NO_SOAP").one()
        assert job.adjudication_json["status"] == "unavailable"
        assert "SOAP policy lookup is not configured" in job.adjudication_json["review_reasons"][0]


def test_worker_retries_transient_soap_failure_and_persists_retry_state(
    tmp_path, monkeypatch, worker_database
) -> None:
    monkeypatch.setattr("backend.app.worker.get_settings", lambda: SimpleNamespace(
        storage_root=str(tmp_path / "uploads"),
        soap_username="sandbox",
        soap_password="test-only",
        soap_endpoint="https://soap.example.test",
        infrastructure_cost_inr_per_hour="",
    ))
    monkeypatch.setattr("backend.app.worker.SecureFileStorage.store_url", lambda *_args: (
        tmp_path / "bill.pdf", "c" * 64, 10
    ))
    monkeypatch.setattr("backend.app.worker.extract_from_paths", lambda *_args, **_kwargs: _extraction_result())

    class FailingSoapAdapter:
        def __init__(self, **_kwargs):
            pass

        def get_policy(self, _policy_number):
            raise SoapCoreError("temporary SOAP outage")

    class RetryCaptured(Exception):
        pass

    def capture_retry(*, exc, countdown):
        assert isinstance(exc, SoapCoreError)
        assert countdown == 1
        raise RetryCaptured

    monkeypatch.setattr("backend.app.worker.SoapAdapter", FailingSoapAdapter)
    monkeypatch.setattr(process_claim_job, "retry", capture_retry)
    with worker_database() as db:
        db.add(ClaimJob(claim_id="CLM_SOAP_RETRY", policy_number="POLICY-1"))
        db.commit()

    with pytest.raises(RetryCaptured):
        process_claim_job.run("CLM_SOAP_RETRY", "POLICY-1", ["https://files.test/bill.pdf"])

    with worker_database() as db:
        job = db.query(ClaimJob).filter_by(claim_id="CLM_SOAP_RETRY").one()
        assert job.status == "processing"
        assert job.progress_stage == "retrying"
        assert job.error == "Retrying after transient SoapCoreError"


def test_worker_detects_exact_duplicate_file_from_prior_claim(
    tmp_path, monkeypatch, worker_database
) -> None:
    from backend.app.db_models import StoredDocument

    monkeypatch.setattr("backend.app.worker.get_settings", lambda: SimpleNamespace(
        storage_root=str(tmp_path / "uploads"), soap_username="", soap_password="",
        infrastructure_cost_inr_per_hour="",
    ))
    monkeypatch.setattr("backend.app.worker.SecureFileStorage.store_url", lambda *_args: (
        tmp_path / "duplicate.pdf", "d" * 64, 10
    ))
    extracted_duplicate_inputs = []

    def extract(_paths, duplicate_files=None):
        extracted_duplicate_inputs.extend(duplicate_files or [])
        result = _extraction_result()
        result["fraud_flags"] = ["duplicate_bill"]
        result["fraud_evidence"] = [{"flag": "duplicate_bill", **duplicate_files[0]}]
        return result

    monkeypatch.setattr("backend.app.worker.extract_from_paths", extract)
    with worker_database() as db:
        db.add(ClaimJob(claim_id="CLM_DUPLICATE", policy_number="POLICY-1"))
        db.add(StoredDocument(
            claim_id="CLM_PRIOR",
            source_url="https://files.test/prior.pdf",
            stored_path="prior.pdf",
            sha256="d" * 64,
            byte_size=10,
        ))
        db.commit()

    result = process_claim_job.run("CLM_DUPLICATE", "POLICY-1", ["https://files.test/duplicate.pdf"])

    assert extracted_duplicate_inputs == [{
        "source_file": "duplicate.pdf",
        "matching_claim_id": "CLM_PRIOR",
        "sha256": "d" * 64,
        "match_type": "exact_file_hash",
    }]
    assert "duplicate_bill" in result["fraud_flags"]
    with worker_database() as db:
        job = db.query(ClaimJob).filter_by(claim_id="CLM_DUPLICATE").one()
        assert job.adjudication_json["fraud_evidence"][0]["matching_claim_id"] == "CLM_PRIOR"
