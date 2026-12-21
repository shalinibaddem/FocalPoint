# Pilot, Rollout and Risk Plan

## Pilot

Start with five claims officers in a supervised, read-only-advisory pilot.

Recommended success gates:

- Evaluation API remains available and status transitions are traceable
- Extraction fields show source-page provenance
- Payable amounts match a deterministic replay of policy rules
- Decision recommendations are not submitted to core until officer authorization
- Failed processing is visible and retryable
- Every override and final action is audit logged

No automated decision should be sent to production until extraction, policy arithmetic and fraud quality have passed agreed gold-set thresholds.

## Rollout Sequence

1. Shadow mode: process claims without officer-visible recommendations or core submission.
2. Assisted mode: show recommendations and evidence to five officers.
3. Controlled launch: enable officer approval and SOAP reconciliation for a limited claim cohort.
4. Expanded rollout: increase the cohort after daily review of accuracy and exceptions.
5. Change freeze only for major policy or claim-type changes; use versioned policy configuration and reproducible evals.

## Risks and Controls

- **Scanned and handwritten documents:** OCR fallback, confidence values and officer review.
- **Near-duplicate documents:** visual verification before fraud labeling.
- **Policy ambiguity:** route to query and require human review; never infer undocumented limits.
- **SOAP session expiry or ambiguity:** renew sessions, reconcile status, persist RequestId and prevent duplicate submission.
- **Wrong financial arithmetic:** Decimal arithmetic, rule ordering, reason strings and line-level audit records.
- **Data residency:** India-hosted storage, database, queue, processing, model, backups and logs.
- **Secret exposure:** environment-only credentials and secret scanning before publication.

## Data and Audit

Retain original files and hashes, extracted values, source references, policy versions, rule results, model and OCR versions, processing retries, officer overrides and final SOAP reconciliation records.
