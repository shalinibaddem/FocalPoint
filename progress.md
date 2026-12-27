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

## Day 3 — Policy Adjudication and Fraud Signals

### Completed

1. **Deterministic policy adjudication slice**
   - Added `backend/app/adjudication.py`, loading the discovered policy clauses and rule values from `evals/policy_discovery.json`
   - Implemented Decimal-based, cited line calculations for listed non-payable items, per-day room limits, proportional reductions on specified associated charges, cataract sub-limits, and plan/age-based co-pay
   - Kept the documented deduction order and emitted line billed/allowed/deducted/payable amounts, adjustment explanations, policy citations, and source references outside the required nested evaluator result
   - Worker retrieves plan, age, sum insured and policy start date from SOAP `GetPolicy`; unknown plans and missing rule facts route to `query`
   - Policy start date alone cannot establish illness onset or continuous coverage; waiting-period cases are flagged for officer verification rather than automatically denied

2. **Fraud and quality signals**
   - Added exact cross-claim file-hash duplicate detection in the worker
   - Added impossible date ordering, conservative itemized-total reconciliation, and cross-document name/age mismatch signals with evidence
   - Avoided total-mismatch alerts when OCR appears incomplete; identity comparisons tolerate short OCR-added name suffixes
   - Signals are review evidence, not fraud conclusions; near-duplicate visual matching is not implemented

3. **Contracts and tests**
   - Persisted separate adjudication evidence and added a backward-compatible database column; left the nested evaluator result keys unchanged
   - Added rule and fraud regression tests, including plan differences, rule order, citations, missing facts, and incomplete OCR handling
   - Full test suite: 26 passed; three existing framework/dependency deprecation warnings
   - Full gold-set reevaluation was started after the first passing test run; at handoff it had processed claims 1–15 of 20, and final metrics were not yet available. The Day 2 report remains the last complete measured baseline until this run finishes.
   - Follow-up run completed: 20/20 extraction predictions, zero processing errors, 35% decision accuracy, and ₹37,633.35 payable MAE. This evaluation does not call SOAP or the policy adjudicator.

### Day 3 Limits and Change Request

- The portal's M7/M7b policy update has not been received. This work encodes only the existing three discovered wordings; no new claim type or co-pay rule is claimed as implemented.
- Room/proportional deduction and total reconciliation depend on heuristic line extraction and document text. Waiting-period exceptions, illness onset, continuous coverage, policy-year exhaustion and ambiguous exclusions require officer review.
- SOAP policy lookup must be configured for policy adjudication. With no SOAP credentials, the worker returns `query` with zero payable and records why no policy decision was made.
- The policy engine is a tested first slice, not validated production-grade adjudication or autonomous fraud detection.

## Next Session Handoff

The original Day 3 handoff items have been addressed except for fraud-label evaluation, full deployment validation, and the M7 request (intentionally excluded per user instruction).

## Day 3/4 Follow-up — Completed

- Added worker integration tests for SOAP policy lookup/selected plan, separate adjudication persistence, unchanged evaluator result keys, missing SOAP configuration and transient SOAP retry state.
- Added adjudication/fraud regressions for ICU caps and inclusive dates, room proportionality, two-eye cataract limits, missing sum insured, exact duplicate evidence and cautious incomplete-bill handling.
- Fixed OCR normalizers for dropped CamelCase boundaries and ICD-10 suffixes. Direct CLM002 verification now extracts diagnosis `Pneumonia`; a two-claim smoke evaluation has complete predictions and zero errors.
- Built `/workbench`: browser queue/detail, source evidence links, stored PDF/photo preview, decision/override form, audit history and metrics API. Original files are served only through authenticated routes constrained to the configured storage root.
- Protected workbench APIs with a constant-time checked shared bearer key from `WORKBENCH_API_KEY`; this is not per-user identity or role-based authorization.
- Wired officer-authorized actions to SOAP with a persisted stable request ID, core reference/status, and reconciliation-before-resubmit behavior for ambiguous prior attempts. Without SOAP credentials, action state is persisted as `unavailable`.
- Kept the exact evaluator `POST /api/eval/claims`, `status_url`, and status/result schema unchanged.
- Full suite: 43 passed, three existing deprecation warnings. The 20-claim report's last completed full run is still 20/20 predictions, zero errors, 35% decision accuracy and ₹37,633.35 payable MAE; this is extraction-only and not policy-adjudication validation. A newer full refresh was stopped at 11/20 due to slow OCR; the two-claim smoke run is not representative.
- Updated README, `ARCHITECTURE.md`, `.env.example` with safe placeholders, Docker Compose environment wiring and this progress log.

## Remaining work / deployment dependencies

1. M7/M7b remains intentionally excluded; don't invent the new claim type or co-pay rule.
2. Fraud precision/recall needs independently labeled fraud examples. Near-duplicate image detection remains unimplemented; exact hash matches are review signals, not findings.
3. Gold-set decision quality is insufficient for autonomous decisions. Improve diagnosis/name/line-item extraction and validate policy adjudication against policy-grounded cases; current gold evaluator bypasses SOAP context.
4. Verify SOAP submission and `RequestId` idempotency against the live sandbox, including session expiry and ambiguous timeouts.
5. Before real-data deployment, configure India-resident infrastructure, TLS and client SSO/identity. The shared API key is only a development/pilot gate; `performed_by` is currently client-supplied.
6. Clean-checkout install, deployment/incognito workflow, repository/history secret scan and public GitHub visibility remain unverified. These require the user's deployment target, secrets management and GitHub access.

## Day 4 — Validation and Pilot Readiness

### Completed

1. **Officer workflow and API regression validation**
   - Ran the complete local test suite: 43 passed, with three existing framework/dependency deprecation warnings.
   - Coverage includes workbench auth, claim listing/detail, stored document access, required override reasons, audit history, stable SOAP request IDs, duplicate-submit prevention, and reconciliation after an ambiguous timeout.
   - Confirmed evaluator API contract coverage remains in the suite; no contract changes were made.
   - Docker Compose configuration validates. Docker Desktop's Linux daemon is not running, so a Compose stack and browser-level workflow could not be started in this environment.

2. **SOAP integration readiness**
   - Offline adapter tests cover expired-session renewal and reuse of the same request ID after session refresh; workbench tests cover a single submission and reconciliation before resubmission.
   - `SOAP_ENDPOINT`, `SOAP_USERNAME`, and `SOAP_PASSWORD` are not configured in the current environment. Live sandbox submission, session expiry and core reconciliation therefore remain unverified.

3. **Complete gold-set evaluation**
   - Ran `scripts/evaluate_gold_set.py` over all 20 gold claims into the separate Day 4 reports, preserving the pre-existing edited reports.
   - Results: 20/20 predictions, 100% coverage, zero processing errors, 35% decision accuracy (7/20), and payable MAE ₹37,633.35.
   - Field F1: patient name 0.5161; admission date 0.8500; discharge date 0.9500; diagnosis 0.6500; total billed 0.8571.
   - Highest-impact extraction follow-up is patient-name recall (12 misses and 3 false positives), followed by diagnosis normalization (7 mismatches). Total-billed extraction has 5 misses. These extraction-only metrics do not validate SOAP-backed adjudication.
   - Six gold rows still pair `approve` with payable below billed total; they remain flagged and unchanged.

4. **Security and deployment review**
   - No `.env` file is present. `.env.example` has placeholder-only database, SOAP and workbench values; Docker Compose syntax validation passed.
   - Scanned tracked/untracked non-ignored working files and reachable Git history diffs for private-key blocks, common access-token formats and password assignments. No credential candidates were found; password-pattern hits were placeholders, variable names or code references.
   - The GitHub origin is configured, but public visibility was not verified. No India-region deployment target, client TLS/SSO, secrets manager or backup/retention environment is available here, so deployment and incognito checks remain open.

### Day 4 Artifacts and blockers

- Evaluation JSON: `evals/day4_gold_set_predictions.json`
- Evaluation summary: `evals/day4_gold_set_predictions.md`
- Day 4 execution plan: `docs/day4_plan.md`
- Remaining blockers: Docker daemon unavailable; SOAP credentials absent; production deployment target and client identity/security configuration unavailable; fraud-label evaluation requires independently labeled fraud examples.

## Day 5 — Extraction Follow-up and Submission Readiness

### Completed local work

- Inspected OCR output from CLM003, CLM005, CLM012 and CLM016. Names were split from labels by OCR delimiters or had joined CamelCase; diagnosis values could appear before their label with lowercase ICD codes.
- Updated extraction parsing for pipe-separated `Patient`/`Member`/`Name` labels and diagnosis values adjacent to or preceding the label. Added regression tests for these source-observed cases.
- Full suite: `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` — **46 passed**, with three existing framework/dependency deprecation warnings. A CLM001 false-positive `name_age_mismatch` caused by OCR joining `Collected` to the member name was fixed and covered.
- Full Day 5 extraction-only evaluation: **20/20** predictions, zero processing errors, patient-name F1 **0.9000** (Day 4: 0.5161), diagnosis F1 **0.7000** (Day 4: 0.6500), decision accuracy **35%**, payable MAE **₹37,633.35**. Decision and payable metrics did not change; this evaluator does not run policy adjudication.
- Artifacts: `evals/day5_gold_set_predictions.json`, `evals/day5_gold_set_predictions.md`, and `evals/day5_adjudication_cases.md`.
- Existing adjudication regressions are now mapped to discovered clauses and expected calculations in the Day 5 case-coverage note. They validate selected rule behavior and citations, not production decision accuracy.

### Remaining blockers

- M7/M7b remains unimplemented because exact portal requirements and expected cases are unavailable; no rule was inferred.
- Live SOAP checks remain blocked by absent credentials; Compose workflow remains blocked by the unavailable Docker Linux daemon.
- Public GitHub visibility, production India-region deployment, client TLS/SSO, secrets management, backup/retention and incognito checks remain unverified without the target environment and access. OCI Hyderabad is confirmed as the Always Free home region, but A1 host capacity was unavailable for both 2 OCPU/12 GB and 1 OCPU/6 GB attempts; see `docs/oci-deployment.md`.
- Fraud precision/recall still needs independently labeled fraud examples.

## 2026-12-27 — Starr Health M7 Change Request

- Implemented admission-date rule versioning effective 2027-01-01. Pre-cutoff admissions retain inpatient classification for same-day care and do not receive the new non-network co-pay.
- Added post-cutoff day-care classification from same-calendar-date admission/discharge or a discharge-summary “day care”/“day-care” marker. Day-care bypasses room caps and proportionate deduction only; all named existing rules remain active.
- Added a 15% non-network co-pay after other deductions, stacked with age co-pay and capped at 30%. Missing network status routes post-cutoff claims to officer review.
- Workbench upload accepts known/unknown hospital network status; an officer can confirm unknown status with an audit reason and the claim is reprocessed before any officer/core decision. Claim type is shown in the claim detail.
- Test-hook result now adds only `claim_type` (`inpatient` or `daycare`) to the pre-existing result fields.
- Five synthetic policy-version evaluation cases: expected payable matched 5/5. Before-version total/mean payable ₹128,800/₹25,760; 2027-version total/mean ₹163,500/₹32,700. See `evals/m7_rule_evaluation.md`.
- Final full test suite: 57 passed; three existing framework/dependency deprecation warnings. A refreshed 20-claim extraction-only evaluation completed: 20/20 predictions, zero errors, 35% decision accuracy, ₹37,633.35 payable MAE; field F1: patient name 0.9500, admission date 0.8000, discharge date 0.9500, diagnosis 0.7000, total billed 0.8571. This extraction metric does not validate policy adjudication.
- Release record: `CHANGELOG.md` (shipped 2026-12-27).
