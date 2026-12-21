from fastapi.testclient import TestClient

from backend.app.main import app


def test_health_and_eval_status_contract(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("backend.app.main.settings.storage_root", str(tmp_path))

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
        body = submit.json()
        assert body["status_url"] == "/api/eval/claims/CLM_TEST_001/status"

        status = client.get(body["status_url"])
        assert status.status_code == 200
        payload = status.json()
        assert payload["status"] in {"queued", "processing", "ready", "failed"}
        if payload["status"] == "ready":
            assert {"decision", "payable_amount", "fields", "fraud_flags"} <= set(payload["result"])
