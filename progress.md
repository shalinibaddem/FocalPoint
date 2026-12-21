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
