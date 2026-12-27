# End-to-end test coverage and user journey

## User story

As a claims officer, I want to open a claim that has been processed, inspect the recommendation and its source evidence, and record a reasoned decision so that I can make a traceable claim decision and submit it to the core system when it is available.

## User journey

1. The officer opens `/workbench` and enters the configured bearer key.
2. The workbench loads the claims queue and metrics. The officer can filter by queued, processing, ready, or failed status.
3. The officer selects a claim. The detail view shows its processing state, recommendation, extracted fields and flags, source evidence, line calculations and policy citations, core submission state, documents, and audit history.
4. The officer follows a source reference to the corresponding stored file and page, then reviews the original document.
5. The officer chooses approve, reject, query, or override, enters a reason and officer ID, and saves the action. An override also requires a decision and payable amount.
6. The service records the officer action and audit event. If SOAP is configured, it submits the action with a stable request ID. On an ambiguous timeout, a retry checks core status before resubmitting.
7. The workbench refreshes the claim and displays its resulting core status and audit history.

## Automated scenario coverage

| Scenario | Coverage and expected behavior | Test location |
| --- | --- | --- |
| Health and evaluator submission | Health endpoint responds; claim submission dispatches work and returns the status URL contract. | `test_health_and_eval_status_contract` — [test_eval_api.py](../tests/test_eval_api.py) |
| Evaluator status and result contract | Status is one of queued/processing/ready/failed; ready responses keep the expected result and field shape. | `test_health_and_eval_status_contract`, `test_ready_status_returns_full_evaluator_result_shape`, `test_claim_result_keeps_evaluator_field_shape` — [test_eval_api.py](../tests/test_eval_api.py) |
| Queue dispatch failure | Broker failure returns an error and persists a failed status with queue failure progress. | `test_queue_dispatch_failure_sets_failed_status` — [test_eval_api.py](../tests/test_eval_api.py) |
| Document extraction and evidence | Mixed PDF/image pages are classified; OCR failures preserve pages; extracted fields and line items retain source page references; representative CLM001 values and OCR normalization are checked. | [test_vertical_slice.py](../tests/test_vertical_slice.py) |
| Policy adjudication | Room proration, copays, waiting periods, unknown plans, sub-limits, missing facts, and fraud/quality signals are exercised, including query routing for uncertain cases. | [test_adjudication.py](../tests/test_adjudication.py) |
| Worker pipeline | Worker task registration, retries, policy context, persisted adjudication, result contract, SOAP-unavailable fallback, and duplicate-file detection are covered. | [test_worker.py](../tests/test_worker.py) |
| Workbench upload | Multiple uploaded files are stored with matching source identifiers and queued for asynchronous processing. | `test_workbench_upload_stores_multiple_files_and_queues_claim` — [test_eval_api.py](../tests/test_eval_api.py) |
| Automated decision audit and step timing | Completed worker recommendations are audited and document storage/extraction/adjudication durations are persisted. | `test_worker_uses_core_plan_persists_adjudication_and_preserves_result_contract` — [test_worker.py](../tests/test_worker.py) |
| Workbench queue, metrics, and detail | Authenticated API calls list claims and metrics and return extraction evidence and adjudication details. | `test_workbench_lists_claim_and_returns_source_evidence` — [test_eval_api.py](../tests/test_eval_api.py) |
| Officer action validation and audit | Override requires an amount; actions before processing is ready are rejected; valid actions persist actor, reason, and values in audit history. | `test_workbench_override_requires_amount_and_logs_reason`, `test_workbench_rejects_actions_before_processing_is_ready` — [test_eval_api.py](../tests/test_eval_api.py) |
| SOAP submission idempotency | A repeated officer action submits once with a stable request ID and returns the saved submission. | `test_officer_action_submits_once_with_stable_soap_idempotency_key` — [test_eval_api.py](../tests/test_eval_api.py) |
| Ambiguous SOAP timeout | Retrying after a simulated timeout reconciles core status without a second submission. | `test_ambiguous_soap_retry_reconciles_before_resubmitting` — [test_eval_api.py](../tests/test_eval_api.py) |
| Protected source documents | Authenticated callers can list and retrieve a claim's stored document; traversal to an unrelated file is rejected. | `test_workbench_can_list_and_serve_only_claim_documents` — [test_eval_api.py](../tests/test_eval_api.py) |
| Workbench entry page | `/workbench` serves the page without embedding claim data in the response. | `test_workbench_page_is_available_without_exposing_claim_data` — [test_eval_api.py](../tests/test_eval_api.py) |
| Gold-set reporting | Exact/mismatched fields, normalization, claim differences, expected-data conflicts, and missing prediction coverage are represented in evaluation reports. | [test_gold_set_evaluation.py](../tests/test_gold_set_evaluation.py) |
| SOAP adapter behavior | Login/policy lookup, session renewal, invalid decisions, and stable request ID reuse after session renewal are covered with test doubles. | [test_soap_adapter.py](../tests/test_soap_adapter.py) |

## Execution record

Command run from the repository root:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider
```

Result: **46 passed**, 3 deprecation warnings, in 40.89 seconds. The warnings concern Starlette's `httpx` test client integration and FastAPI's `on_event` startup hook. The representative CLM001 extraction case also verifies that OCR-joined `Collected` text is not emitted as a false cross-document name mismatch.

## Coverage boundary

This run is the full automated pytest suite. It exercises API, worker, extraction, adjudication, and SOAP flows using FastAPI's in-process test client, temporary SQLite databases, and mocked SOAP/queue dependencies. It does not launch a real browser, database/Redis services, or a live SOAP sandbox. The HTML page availability is checked, while the interactive browser journey (connect, filter, open source page, save an action, and visually verify refresh) is not covered by browser automation. The test results therefore support service and workflow behavior in the covered fixtures; they do not establish production integration or visual UI behavior.
