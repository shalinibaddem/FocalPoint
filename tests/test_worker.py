import httpx

from backend.app.celery_app import celery_app
from backend.app.worker import _is_transient_error, process_claim_job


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