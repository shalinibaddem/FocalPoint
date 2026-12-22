# Progress

## Day 1 — Setup, Discovery and Foundation

### Completed

1. **Dataset inventory**
   - 60 claims indexed and directories present
   - 286 files: 144 PDFs and 142 JPGs
   - 144 PDF pages; all appear scanned or text-sparse
   - 20 gold claims present with all required fields
   - No exact duplicate hashes found
   - 2,094 stricter near-duplicate JPG candidates require visual verification
   - Created `scripts/inventory_dataset.py`
   - Reports: `evals/dataset_inventory.json` and `.md`

2. **Gold-set baseline**
   - Validated all 20 gold records, claim files and decisions
   - Distribution: 6 approve, 12 partial, 2 query
   - Payable range: ₹24,000–₹131,400
   - Mean payable: ₹57,450.75
   - Field coverage: 20/20 for name, dates, diagnosis and billed total
   - Created `scripts/baseline_gold_set.py`
   - Reports: `evals/gold_set_baseline.json` and `.md`

3. **Policy discovery**
   - Extracted all three policy wordings
   - Documented 16 clauses per policy
   - Captured waiting periods, limits, proportional deductions, sub-limits, exclusions and co-pay
   - Mapped the intended deduction order
   - Created `scripts/discover_policies.py`
   - Reports: `evals/policy_discovery.json` and `.md`

4. **SOAP sandbox integration**
   - Discovered SOAP endpoint and operations
   - Verified live Login and `GetPolicy`
   - Implemented session renewal and bounded retries
   - Implemented idempotency via `RequestId`
   - Created `backend/integrations/soap_adapter.py`
   - Created `docs/soap_discovery.md`
   - Created `.env.example`
   - Added `tests/test_soap_adapter.py`
   - Three SOAP unit tests pass

5. **Application scaffold**
   - Added FastAPI application with Pydantic claim/document/result models
   - Added SQLAlchemy persistence for PostgreSQL, with SQLite as the local default
   - Added Redis/Celery configuration and a persisted worker entry point
   - Added secure SHA-256 file storage and document metadata persistence
   - Added health and readiness endpoints
   - Added exact `POST /api/eval/claims` and status URL contracts
   - Added Docker Compose, Dockerfile, requirements and expanded `.env.example`
   - Added architecture and India data-residency documentation
   - Added API contract tests

6. **Vertical slice implementation**
   - Added PDF native-text and OCR fallback document extraction
   - Added CLM001 extraction for name, dates, diagnosis and billed total
   - Applied identifiable clause 5.1 deductions and persisted a partial ₹51,300 result
   - Added OCR/render dependencies and CLM001 regression coverage
   - Documented the pipeline in `docs/vertical_slice.md`

7. **Day 1 documentation and rollout package**
   - Expanded README with setup, API, Docker and reproducibility instructions
   - Added discovery and rollout planning documentation
   - Added policy and gold-set inventory notes
   - Added baseline metrics report and pending metric definitions
   - Added the Day 1 deliverable checklist
   - Added `.gitignore` protection for secrets, databases and runtime uploads
   - Confirmed India data residency and SOAP credential handling

### Day 1 Status

Complete: discovery, baseline, policy mapping, SOAP contract, application scaffold, representative vertical slice and documentation are finished.

## Day 2 — Page-Aware Ingestion, Provenance and Evaluation

### Completed

1. **Extraction contracts and source evidence**
   - Added typed page/document classification, extracted-field evidence, source references, line items and progress schemas
   - Preserved the evaluator result fields and allowed processing/decision values
   - Persisted extraction evidence separately from the required result JSON
   - Added a backward-compatible startup schema update for existing databases

2. **Page-aware multi-file extraction**
   - Extracted PDF text per page, with OCR fallback for scanned pages; treated each image as a page
   - Added heuristic page classification: bill, discharge, prescription, ID or other
   - Retained page identity when OCR/rendering fails so one bad page does not erase the remaining extraction
   - Added tests for mixed-category PDFs, images and page-level OCR failures

3. **Field and line-item provenance**
   - Attached source filename and page to extracted fields and parsed billed line items
   - Kept evidence in a separate `extraction` status-response field so the nested evaluator `result` remains compatible
   - Added regression coverage for source pages and line-item amounts
   - Bounding boxes are represented in the contract but are not yet populated; confidence is currently heuristic, not calibrated

4. **Queued processing, progress and retries**
   - Replaced API-process background execution with Celery task dispatch
   - Persisted download/extraction stage, percentage and status message
   - Added bounded retries with backoff for transient network/database failures; permanent errors reach `failed`
   - Made stored-document metadata idempotent on retries and registered the worker task for the Compose worker
   - Added tests for queue dispatch, broker failure, task registration and retry classification

5. **Reproducible gold-set evaluation**
   - Added `scripts/evaluate_gold_set.py` to run the current pipeline over the 20 gold claims and report per-field precision/recall/F1, decision accuracy, payable MAE and per-claim differences
   - Generated `evals/gold_set_predictions.json` and `evals/gold_set_predictions.md`; smoke runs write separately labeled sample reports
   - Full-set run: 20/20 predictions, 0 processing errors, 35% decision accuracy, payable MAE ₹37,633.35
   - Field F1: patient name 0.4516; admission date 0.8500; discharge date 0.9500; diagnosis 0.1500; total billed 0.8571
   - The evaluator flags six gold rows where `approve` is paired with payable below total billed; source labels were not silently changed

6. **Validation and known limits**
   - Full test suite: 18 passed; three framework/dependency deprecation warnings
   - The measured baseline shows extraction and decision quality remain insufficient for autonomous adjudication; policy rules beyond the existing representative deductions are not yet implemented
   - Page classification and line-item parsing are heuristic; bounding boxes, calibrated confidence, comprehensive fraud checks and verified rule-engine coverage remain future work

### Day 2 Status

Complete: page-aware multi-file extraction, provenance, durable queue dispatch with retries/progress, and a reproducible 20-claim evaluation report are implemented and tested. The measured metrics are baseline diagnostics, not production performance claims.
