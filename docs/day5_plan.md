# Day 5 Plan — Final Implementation and Submission Readiness

## Goal

Use Day 5 to implement the confirmed change request, close the highest-value validation gaps that can be handled locally, and produce a reviewable submission package. Keep officer authorization in the decision path and preserve the required evaluator API contract.

## Starting point

- Day 4 completed the local regression suite (43 passed), the full 20-claim extraction report, offline SOAP resilience coverage, and a repository security/configuration review.
- The Day 4 full-set baseline is 20/20 predictions, zero processing errors, 35% decision accuracy, and ₹37,633.35 payable MAE. It is extraction-only and does not validate SOAP-backed policy adjudication.
- Current limits include name and diagnosis extraction errors, no policy-grounded adjudication evaluation set, no independently labeled fraud set, and no live SOAP or deployment verification.
- The portal's M7/M7b details are not in the repository. Do not infer the new claim type, co-pay rule, limits, effective dates, or expected results.

## Work order

### 1. Capture and scope the change request

- Obtain the portal's exact M7/M7b wording, examples, affected products/plans, effective dates, calculation basis, interaction with existing rules, and expected evaluation cases.
- Record the received requirements and provenance in a change-request note before coding.
- If the request is still unavailable, mark M7 blocked and continue with the independent work below. Do not implement illustrative rules from `Complete Context & Requirements.md`.

**Done when:** a reviewer can trace each new behavior to supplied change-request evidence, or see the blocker and the exact missing inputs.

### 2. Implement the confirmed change

Only after the request is available:

- Add the new claim type through the existing extraction and adjudication paths, with explicit schema and routing behavior.
- Add the new co-pay as a versioned, policy-grounded deterministic rule using `Decimal`, documented ordering and line-level explanations/citations.
- Route missing or ambiguous required facts to officer review; do not infer undocumented terms.
- Add regression cases for normal, boundary, missing-fact and interaction scenarios using supplied expected results.
- Update the changelog, policy notes, workbench explanation if needed, and evaluation report without changing the evaluator response contract.

**Done when:** supplied M7/M7b examples and regression cases pass, each deduction is explainable, and the updated feature and evaluation scope are documented.

### 3. Improve and measure the highest-impact extraction gaps

- Use the Day 4 error report to focus first on patient-name recall, then diagnosis normalization, then total-billed misses.
- Inspect representative false negatives and false positives against their source documents before changing parsing behavior.
- Keep fixes bounded to demonstrated document patterns and add a regression case for each confirmed fix.
- Run the full 20-claim evaluator once after changes and save a separate Day 5 JSON/Markdown snapshot. Report field metrics, decision accuracy, payable MAE, coverage and errors; compare to Day 4 without changing gold labels.

**Done when:** each change is tied to a source-backed failure, the complete report is reproducible, and all metric changes and known limits are stated.

### 4. Validate policy behavior independently of extraction

- Create a small policy-grounded adjudication case set from the discovered wording and verified examples, with input facts, expected line calculations, citations and outcomes.
- Cover rule order and combinations already implemented, including room limits/proportional reductions, non-payables, sub-limits and co-pay where the wording supports them.
- Report these as rule-engine validation, separate from gold-set extraction metrics. Do not claim production accuracy from synthetic cases.

**Done when:** deterministic rule cases cover the currently implemented rule paths, with calculations independently checkable against cited clauses.

### 5. Complete environment-dependent checks when access is available

- Start the Compose stack and walk the queue-to-audit officer flow once Docker Desktop is available.
- With authorized sandbox credentials, exercise SOAP success, expired session, duplicate request and ambiguous timeout/reconciliation, recording sanitized outcomes only.
- With an approved deployment target and client identity/security setup, verify India-region placement, TLS, SSO, secrets, backups/retention and the incognito workflow.
- If an environment or credential is unavailable, record the exact dependency and do not imply that the check passed.

**Done when:** each check has a dated outcome and evidence, or a named external dependency and blocker.

### 6. Final repository and submission review

- Re-run the repository and reachable-history secret review; keep credentials and claim contents out of tracked files and logs.
- Review `.env.example`, `README.md`, `ARCHITECTURE.md`, rollout notes and the changelog for consistency with the implemented behavior and documented limitations.
- Verify the evaluation endpoint and result schema remain unchanged.
- Review Git history and repository visibility. Do not fabricate commit timing or claim public visibility without access to verify it.
- Run the final local regression suite and record the command, result and warnings in `progress.md`.

**Done when:** the clean handoff accurately separates verified local behavior from external deployment checks that remain open.

## Suggested sequence

1. Check for the exact M7/M7b portal request and record the source.
2. Implement and test the change request if its requirements are available.
3. Make source-backed extraction fixes and generate the full Day 5 evaluation snapshot.
4. Add/run policy-grounded rule cases for implemented adjudication behavior.
5. Attempt environment-dependent validation only where the required environment and credentials exist.
6. Run final regression and security/configuration review; update `progress.md` and submission docs.

## Day 5 exit criteria

- Confirmed change-request behavior is implemented and regression-tested, or M7/M7b is explicitly blocked for missing source details.
- A full Day 5 20-claim extraction report exists if the local evaluation can complete; its scope is labeled correctly.
- Existing policy rules have independently checkable, clause-cited test cases.
- Final tests, secret/configuration review and API contract status are recorded.
- Live SOAP, public GitHub, India-region deployment and incognito checks are reported as verified only if actually exercised.

## Out of scope

- Guessing M7/M7b rules or labels from illustrative examples.
- Claiming fraud precision/recall without independent labels.
- Autonomous production decisions while extraction and policy quality remain unvalidated.
- Deploying or sending real claim data before the client environment, identity controls and residency requirements are configured.

## Execution record

### Completed local work

- Inspected OCR output from CLM003, CLM005, CLM012 and CLM016. Confirmed names are sometimes separated from labels by pipes, CamelCase is common, and diagnosis values can precede their labels or contain lowercase ICD suffixes.
- Updated name and diagnosis parsing for those observed OCR layouts and added regression coverage in `tests/test_vertical_slice.py`.
- Full local suite: `.venv\Scripts\python.exe -m pytest -q` — **45 passed**, with three existing deprecation warnings.
- Full gold-set evaluation: `.venv\Scripts\python.exe scripts\evaluate_gold_set.py --json-out evals\day5_gold_set_predictions.json --markdown-out evals\day5_gold_set_predictions.md` — **20/20 predictions**, zero processing errors, patient-name F1 **0.9000** (Day 4: 0.5161), diagnosis F1 **0.7000** (Day 4: 0.6500), decision accuracy **0.35**, payable MAE **₹37,633.35**. The evaluator remains extraction-only.
- Added `evals/day5_adjudication_cases.md`, mapping existing deterministic regression cases to discovered policy clauses. These cases validate selected calculations and citations, not production decision accuracy.

### Blocked external work

- M7/M7b implementation remains blocked: exact portal wording, claim type, co-pay rule and expected results were not present in the repository. No new policy behavior was inferred.
- Live SOAP submission/session/reconciliation checks remain blocked because SOAP credentials are not configured.
- Compose browser workflow remains blocked because Docker Desktop's Linux daemon is unavailable.
- Public visibility, client India-region deployment, TLS/SSO, secrets-management, backup/retention and incognito checks remain unverified because access and target configuration are unavailable.
- Fraud precision/recall remains unavailable without independently labeled fraud cases.
