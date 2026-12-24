# Day 4 Plan — Integration Validation and Pilot Readiness

## Goal

Validate the officer review-to-SOAP workflow, make the current quality limits measurable, and prepare a clean handoff for Day 5. The planned Day 4 workbench and SOAP adapter are already implemented; this plan closes their verification gaps and avoids duplicating completed implementation.

## Priority 1 — Verify the officer workflow end to end

- Start the application and worker using the documented local setup.
- Process representative claims, including a partial decision, an uncertain case routed to `query`, and a claim with a quality signal.
- Walk through queue, claim detail, source document preview, extraction/adjudication evidence, officer action, reason capture, and audit history.
- Confirm evaluator response fields and status values remain unchanged.
- Record any broken steps and fix them before moving on.

**Done when:** a reviewer can trace each recommended amount to source evidence, submit or override an action with a reason, and see the action in the audit history.

## Priority 2 — Validate SOAP reliability against the sandbox

- Verify login, session expiry and refresh against the live sandbox.
- Exercise a successful action and confirm the stored core reference/status.
- Exercise duplicate action requests and confirm the stable `RequestId` prevents duplicate business submission.
- Exercise timeout/ambiguous response behavior, confirm `needs_reconciliation`, and verify reconciliation occurs before any resubmission.
- Capture sanitized request outcomes and timings; do not record credentials or claim contents in logs.

**Done when:** successful, duplicate, expired-session and ambiguous-timeout paths have documented outcomes, with no duplicate action submitted in the tested cases.

## Priority 3 — Establish a reproducible evaluation snapshot

- Run the full 20-claim extraction evaluation once and preserve the complete report.
- Confirm all claims are represented and report prediction coverage, processing errors, per-field F1, decision accuracy and payable MAE.
- Keep extraction-only metrics clearly labeled; they do not validate SOAP-backed policy adjudication.
- Inspect diagnosis, patient-name and line-item errors and rank the top few extraction fixes by likely impact.
- Do not fabricate fraud precision/recall: the repository lacks independently labeled fraud examples.

**Done when:** one complete, reproducible evaluation report exists with its scope and limitations stated, and the next extraction improvements are prioritized.

## Priority 4 — Review security and deployment blockers

- Check tracked files and recent Git history for credentials, tokens, `.env` files or claim data; redact findings and rotate exposed credentials as needed.
- Verify `.env.example` uses placeholders and enumerate required configuration.
- Review workbench shared-key behavior, authenticated document routes, storage-root restrictions and sanitized logging.
- List deployment requirements that cannot be verified locally: India-resident infrastructure, TLS, client SSO/identity, secrets management and backup/retention controls.
- Confirm public repository, deployment target and access are available before attempting external publication or live deployment.

**Done when:** local security checks are recorded and all remaining external deployment dependencies have a named owner or are called out for Day 5.

## Suggested sequence

1. Run the local stack and complete the officer workflow with representative claims.
2. Validate sandbox SOAP session, idempotency and reconciliation behavior.
3. Run and preserve the complete gold-set evaluation.
4. Review secrets, configuration and deployment readiness.
5. Update `progress.md` with commands, outcomes, evidence links and any blockers.

## Out of scope

- M7/M7b behavior: the portal request and examples have not been supplied, and prior instructions explicitly exclude inventing the new claim type or co-pay rule.
- Production deployment or real-data use without the client's India-region environment, TLS, identity and secrets-management setup.
- Fraud precision/recall claims without labeled fraud examples.

## Day 4 exit criteria

- Officer review and audit workflow is demonstrated locally.
- SOAP success, session expiry, idempotency and reconciliation behavior is verified or has a specific blocker recorded.
- A complete extraction evaluation snapshot is available and not presented as adjudication validation.
- Security and deployment blockers are recorded for Day 5.

## Execution record

- Full suite: **43 passed**, three existing deprecation warnings.
- `docker compose config -q`: passed. Container startup was blocked because Docker Desktop's Linux daemon was not running.
- Offline SOAP adapter and workbench tests passed, covering session renewal, stable request IDs, duplicate-send prevention and reconciliation after ambiguous timeout. Live sandbox checks were blocked because SOAP environment credentials were not configured.
- Full extraction-only evaluation: **20/20** predictions, **0** processing errors, **35%** decision accuracy, payable MAE **₹37,633.35**. Field F1: patient name **0.5161**, admission date **0.8500**, discharge date **0.9500**, diagnosis **0.6500**, total billed **0.8571**.
- The next extraction priorities are patient-name recall, diagnosis normalization, and total-billed recall. No fraud precision/recall is reported because independently labeled fraud examples are unavailable.
- Working-tree and reachable-history scans found no candidate credentials. GitHub public visibility and production deployment could not be verified because the deployment/access setup is unavailable.
- Detailed results: `evals/day4_gold_set_predictions.md` and `evals/day4_gold_set_predictions.json`; run notes: `progress.md`.
