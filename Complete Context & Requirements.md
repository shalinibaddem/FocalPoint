# Starr Health Claims Copilot: Problem Statement & Complete Implementation Guide

> Source-grounded brief, followed by clearly labeled illustrative examples and suggested implementation roadmap. The source brief is reproduced in Section 1 with the sandbox password redacted.

## 1. Source brief (reproduced from the user, with credentials redacted)

The following section is the **authoritative problem statement** supplied by you, with the sandbox password redacted to avoid accidental disclosure in a public repository. Everything after this section is an explanation, example, or proposed implementation, **not a claim that the ZIP or SOAP sandbox was verified**.

Starr Health Claims Copilot: deploy into an insurer in 5 days
⤓ Claims pack (dataset)
Overview
Starr Health, a health insurer, processes 40,000 claims a month. Each claim means a claims officer reading 10 to 40 pages (hospital bills, discharge summary, prescriptions, lab reports, ID), applying policy rules (room rent capping, waiting periods, co-pay, non-payable items), spotting fraud and deciding. Turnaround is 4 days and the regulator wants it faster. Deploy a claims copilot into their environment. Their core system is a legacy SOAP service, data must stay in India, and the client will change the scope mid-week.
Architecture expected (multiple systems)
Document ingestion with OCR or a vision model (async, queued) → deterministic rules engine plus LLM clause reasoning with citations → fraud signals → officer workbench → SOAP core adapter → audit log and evals.
You get
- 60 synthetic claim files: scanned PDFs and phone photos, some handwritten, some duplicated or tampered.
- 3 policy wordings (PDF).
- A hosted mock core system: SOAP/XML, 2 to 6 second responses, sessions that expire.
- A gold set of 20 claims with the expected payable amount and decision.
Claims pack: 60 claim files, 3 policy wordings and the 20-claim gold set: https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832538736-starr_claims_v1.zip. Core system (SOAP sandbox): https://d1zpa9eaxy19y4.cloudfront.net (operations at /; username sandbox, password [REDACTED: provide via environment variable]).
Test hook our automated tests use (keep it exactly; enable it with an env flag on your deployment): POST /api/eval/claims with {"claim_id", "policy_number", "files": ["<url>", ...], "network": true} downloads the files and queues the claim, returning {"status_url"}. GET on the status URL returns {"status": "queued|processing|ready|failed", "result": {"decision": "approve|partial|reject|query", "payable_amount", "fields": {"patient_name", "admission_date", "discharge_date", "diagnosis", "total_billed"}, "fraud_flags": ["duplicate_bill|impossible_dates|total_mismatch|name_age_mismatch", ...]}}. Decisions: approve = pay in full, partial = pay less than billed, reject = nothing payable, query = send back to an officer.
We send hidden claims one after another, including planted fraud. Your GitHub repo must be public, created after the brief unlocks.
Core requirements
Mandatory
- M1 Discovery, architecture and rollout plan: a pilot with 5 officers, success metrics, risks, and your data residency approach.
- M2 Ingestion pipeline: multi-file upload, page classification (bill, discharge, prescription, ID, other), and structured extraction (patient, admission and discharge dates, diagnosis, line items with amounts). Async with retries and progress.
- M3 Adjudication: deterministic rules (proportional room-rent deduction, co-pay, sub-limits, waiting periods, non-payables) plus LLM interpretation of policy clauses with citations to the policy text. A payable amount with a reason on every line.
- M4 Fraud and quality signals: duplicate bills across claims, impossible dates, totals that don't match their lines, name or age mismatches between documents.
- M5 Officer workbench: a queue; a claim view where every extracted field links to its source page; approve or override with a reason (overrides are logged); turnaround metrics.
- M6 Core integration: a SOAP adapter with session handling, retries and idempotency, pushing decisions and reconciling status.
- M7 Change request (unlocks in your portal on 23 Dec, 10:00 AM): a new claim type and a new co-pay rule. Ship it with a changelog and updated evals.
Good to have
- G1 Reproducible evals: field-level F1, payable amount error, decision accuracy, ₹ cost per claim, latency per step.
- G2 An audit trail of every automated and human decision.
Bonus
Handwritten Hindi documents. An officer chat grounded on one claim's documents. A Docker Compose install for on-prem.
Evaluation checklist
AreaWhat we look forPoints
Discovery, architecture, rollout
Realistic, risk-aware, residency covered
8
Extraction pipeline
Field accuracy on hidden claims, async robustness
18
Adjudication
Payable amount accuracy with correct citations
20
Fraud signals
Catches the planted cases, few false alarms
10
Officer workbench
Source highlights, overrides, audit
12
Core adapter
Sessions, retries, idempotency
10
Change request
Shipped in time, evals updated
12
Evals and engineering
Reproducible evals, docs, tests, deployment
10
Bonus
Any bonus feature, working live
+30
Walkthrough will ask about: which decisions you kept out of the LLM and why, how an officer can trust a number, and how you handled the change request.

---

## Grounding and interpretation guide

- **Source-grounded requirements:** Claim volume, document/page counts, input pack, five-day constraint, architecture, mandatory M1–M7, optional G1–G2, bonus items, evaluation points, test API shape, India residency, mock SOAP behavior and GitHub timing are taken from the source brief above.
- **Implementation recommendations, not source facts:** Next.js, FastAPI, Redis/Celery, PostgreSQL, RAG/pgvector, sample database schema, source bounding-box JSON, endpoint names other than the required test hook, five-day task allocation, pilot performance goals and suggested test cases.
- **Illustrative data, not real claims:** Rahul Sharma, sample dates, diagnoses, bills, room-rent caps, co-pay percentages, itemized payout and SOAP XML envelopes. Do **not** use these as real policy terms or expected outputs.
- **Unverified external artifacts:** The supplied claims pack and SOAP sandbox have not been inspected for this document. Exact policy clauses, gold labels, SOAP operations and new change-request details must be read from the actual artifacts/portal.
- **No invented requirements:** Where the brief is silent (e.g. authentication model, exact model/provider, policy limits, financial rounding, status URL format), the implementation guidance expresses options rather than mandates.

---

## 2. What the problem means

This is not merely a chatbot. Build a **working end-to-end insurance claims decision-support system** that can accept medical documents, understand them, apply real policy rules, detect quality/fraud problems, present evidence to a human officer, and safely submit the final decision to a legacy core system.

A typical workflow currently requires an officer to open 10–40 pages, transcribe identifying information, understand coverage, verify expenses, identify anomalies, calculate payment and update the company’s system. Your application helps shorten that workflow while keeping financial outcomes explainable.

### Example user journey

1. Officer selects **New Claim**, adds policy number, uploads hospital bill, discharge summary, prescription and ID.
2. API creates a claim, stores files and enqueues processing; UI shows status.
3. Worker renders pages, classifies them and extracts structured fields.
4. Relevant policy clauses are retrieved and cited.
5. Deterministic engine applies coverage, eligibility, caps, co-pay, non-payables and rounding.
6. Fraud/quality checks produce flags with evidence.
7. Workbench shows recommended decision, amount, source-page highlights and deduction explanations.
8. Officer approves, requests clarification, rejects or overrides with a mandatory reason.
9. SOAP adapter submits only authorized decisions and reconciles the core-system result.
10. Audit/evaluation systems record how every outcome was reached.

### Example structured data

```json
{
  "claim_id": "CLM-101",
  "patient": {"name": "Rahul Sharma", "age": 35},
  "hospitalization": {
    "admission_date": "2026-10-10",
    "discharge_date": "2026-10-15",
    "diagnosis": "Appendicitis"
  },
  "billing": {
    "total_billed": 150000,
    "line_items": [
      {"description": "Room Charges", "amount": 30000},
      {"description": "Surgery", "amount": 80000},
      {"description": "Medicines", "amount": 20000},
      {"description": "Diagnostics", "amount": 15000},
      {"description": "Administration", "amount": 5000}
    ]
  },
  "source_references": []
}
```

*This is fabricated data to explain the design, not content verified in the supplied ZIP.*

---

## 3. Insurance rules and why deterministic calculations matter

### 3.1 Proportional room-rent limits

Illustration: policy permits ₹4,000/day, actual room costs ₹6,000/day. If the **actual policy wording** calls for proportional deductions on certain associated charges:

`eligible_ratio = 4000 / 6000 = 0.6667`

For ₹60,000 expenses genuinely subject to that clause: `60000 × 0.6667 ≈ ₹40,000` eligible. You must verify which items are subject to proportional reduction; do not apply this hypothetical formula to every item.

### 3.2 Co-pay

If a policy explicitly sets a 20% co-pay on ₹1,00,000 of eligible expenses, insurer share is ₹80,000. Implement the arithmetic in code, with money represented by `Decimal` and policy-specific rounding.

```python
from decimal import Decimal

def apply_copay(amount: Decimal, percentage: Decimal) -> Decimal:
    return amount * (Decimal("1") - percentage / Decimal("100"))
```

### 3.3 Sub-limits

If a covered procedure costs ₹65,000 and its policy-specific limit is ₹40,000, allowance before other applicable rules is `min(65000, 40000) = ₹40,000`.

### 3.4 Waiting periods

Compare effective coverage date, treatment date, condition/procedure category and any exclusions or exceptions. Never guess a waiting-period length.

### 3.5 Non-payable items

Determine exclusions using the **actual policy wording**, not a generic list. Some administrative or personal expenses may be excluded only under a particular contract.

### 3.6 Rule ordering

This is critical: individually correct formulas can give the wrong overall payable amount if applied in the wrong sequence. Parse and encode each policy’s explicit deduction order, cap base, applicable lines, rounding and exceptions. Record every intermediate amount.

### Separate responsibilities

**LLM / vision model:** read documents, extract structured facts, identify relevant clauses, interpret language, generate evidence-grounded explanations.

**Deterministic program:** add amounts, check dates, enforce explicit caps, calculate co-pay, reconcile totals, calculate final payable amount and determine machine-testable flag conditions.

If a policy clause is ambiguous or evidence is insufficient, return `query` rather than inventing a confident outcome.

---

## 4. Recommended architecture and technologies

| Layer | Suggested technology | Purpose |
|---|---|---|
| Frontend | Next.js, React, Tailwind | Workbench, upload, review |
| Backend | Python, FastAPI | REST endpoints, validation |
| Database | PostgreSQL | Claims, fields, rules, audits |
| Async work | Redis + Celery | Queued OCR and processing |
| PDF | PyMuPDF | Extract native text, render scans |
| Images/OCR | OCR and India-compliant vision deployment | Scans and handwriting |
| Validation | Pydantic | Typed extraction schema |
| RAG | Policy text + PostgreSQL/pgvector | Find clauses with page citations |
| Arithmetic | Python `Decimal` | Repeatable payment rules |
| SOAP | Zeep or XML/HTTP adapter | Legacy core integration |
| Viewer | PDF.js | Page and region highlights |
| Packaging | Docker Compose | Reproducible setup/on-prem bonus |
| Tests | Pytest | Gold-set and regression tests |

This is a suggested stack, not a requirement that all technologies be used.

### Processing pipeline

1. **API:** authenticate, accept files, validate claim and policy IDs.
2. **Secure storage:** store originals and SHA-256 file hashes, record metadata.
3. **Queue:** enqueue claim job and persist `queued` status.
4. **Worker:** fetch file, identify pages, render where needed.
5. **Classifier:** assign a document class *per page*.
6. **Extraction:** native text first; OCR/vision fallback for scans; validate JSON.
7. **Provenance:** attach file, page, bounding box, OCR span, confidence to each field.
8. **Rules/RAG:** retrieve exact policy version, identify clauses and apply calculations.
9. **Fraud checks:** match hashes/bill references and validate invariants.
10. **Finalize:** store recommendation and result, set `ready`; officer may review.
11. **SOAP:** only submit final authorized action, log and reconcile.

Keep processing statuses `queued | processing | ready | failed` separate from decisions `approve | partial | reject | query`. Persist progress and retry counts in the database. Use bounded retries; escalate permanently unreadable documents to review.

### Suggested application API

```text
POST /api/claims
GET  /api/claims
GET  /api/claims/{claim_id}
GET  /api/claims/{claim_id}/status
POST /api/claims/{claim_id}/approve
POST /api/claims/{claim_id}/override
GET  /api/metrics
POST /api/eval/claims           # exact required hook
GET  <returned status_url>      # exact evaluator contract
```

### Policy-clause retrieval

1. Extract policy PDF text with stable page and section references.
2. Chunk by meaningful clause/section rather than arbitrary characters where possible.
3. Attach policy ID and policy version to each chunk.
4. Retrieve candidates by policy ID plus semantic/keyword relevance.
5. Validate any extracted numeric limits against source text.
6. Present citations, e.g. `policy_id`, `page`, `section`, and excerpt.
7. Route ambiguous interpretations for officer review.

Illustrative policy evidence:

```json
{
  "rule": "room_rent_cap",
  "allowed_amount_per_day": 4000,
  "citation": {"policy_id": "POLICY_A", "page": 12, "section": "Room Rent"}
}
```

Do not treat illustrative clauses as rules from the actual policies.

---

## 5. Fraud and data-quality signals

### Duplicate bill across claims

Store file SHA-256 hashes for exact duplicates, and normalize hospital/invoice/date/amount identifiers for near-duplicates. Consider image similarity for rescanned or slightly modified copies. A duplicate is a review signal, not automatically proof of fraud.

```python
import hashlib

def file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
```

Flag: `duplicate_bill`.

### Impossible dates

Discharge before admission is inconsistent; compare cross-document dates too.

```python
def impossible_dates(admission, discharge) -> bool:
    return discharge < admission
```

Flag: `impossible_dates`.

### Total mismatch

Compare extracted invoice totals against line sums, explicitly accounting for taxes, deposits, discounts and adjustments. Flag unresolved material discrepancies as `total_mismatch`.

### Name/age mismatch

Compare identifying information across ID, hospital bill, discharge papers and other documents with normalized spelling and age tolerance where justified. Flag inconsistent values as `name_age_mismatch` and show both sources.

**Never equate a flag with a fraud conviction.** If critical uncertainty remains, recommend `query` and ask an officer to review.

---

## 6. Officer workbench

Build screens for the claim queue, upload, processing status, full claim view and metrics.

A claim view should display:
- Claim, policy and patient identifiers.
- Original uploaded pages in a PDF/image viewer.
- Extracted name, age, dates, diagnosis and line items.
- Clickable source references that scroll to/highlight the relevant original page region.
- Itemized billed, deducted and payable amounts.
- Exact clause references plus explanation for **every** deduction.
- Fraud alerts with evidence and review acknowledgment.
- AI recommendation and officer final action.
- Audit trail and timestamps.

### Example itemized breakdown (illustrative only)

| Item | Billed | Payable | Reason |
|---|---:|---:|---|
| Surgery | ₹80,000 | ₹70,000 | Policy limit |
| Room | ₹30,000 | ₹20,000 | Room cap |
| Medicines | ₹20,000 | ₹20,000 | Eligible |
| Tests | ₹15,000 | ₹2,000 | Applicable limit |
| Admin fees | ₹5,000 | ₹0 | Excluded |
| **Total** | **₹1,50,000** | **₹1,12,000** | |

Example source reference:

```json
{
  "field": "admission_date", "value": "2026-10-10",
  "source_file": "discharge.pdf", "page": 2,
  "bounding_box": [120, 180, 280, 210]
}
```

Action buttons: **Approve**, **Reject**, **Request clarification**, **Override**. On override require free-text reason and record who changed what, when, from/to values, and applicable rules version.

---

## 7. SOAP core integration

The insurer’s SOAP/XML sandbox may respond slowly (2–6 seconds) and expire sessions. Keep a dedicated `soap_adapter.py` behind a clear interface:

- Authenticate and renew an expired session.
- Map internal decision types to the actual SOAP operation schema/WSDL.
- Submit only officer-authorized decisions where required.
- Handle simulated latency/timeouts gracefully.
- Apply bounded backoff on transient failures.
- Persist a stable submission idempotency key and request fingerprint.
- On ambiguous timeout, **reconcile status before retrying**, preventing double submission.
- Record request metadata, sanitized response, core reference and status.

A conceptual SOAP envelope (not guaranteed to match the real sandbox):

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <SubmitClaim>
      <ClaimID>CLM-1024</ClaimID>
      <Decision>partial</Decision>
      <PayableAmount>112000</PayableAmount>
    </SubmitClaim>
  </soap:Body>
</soap:Envelope>
```

Investigate the sandbox’s actual operation contract before implementing the wire messages. Keep `SOAP_USERNAME` / `SOAP_PASSWORD` in environment configuration, not committed code.

---

## 8. Database schema proposal

**claims:** `id`, `claim_id`, `policy_number`, `patient_name`, `status`, `decision`, `total_billed`, `payable_amount`, `created_at`, `updated_at`.

**documents:** `id`, `claim_id`, `filename`, `document_type`, `file_hash`, `storage_path`, `processing_status`.

**extracted_fields:** `id`, `claim_id`, `document_id`, `field_name`, `field_value`, `confidence`, `page_number`, `bounding_box`.

**claim_line_items:** `id`, `claim_id`, `description`, `billed_amount`, `allowed_amount`, `deduction_amount`, `deduction_reason`, `policy_clause_id`.

**fraud_flags:** `id`, `claim_id`, `flag_type`, `evidence`, `severity`, `created_at`.

**audit_logs:** `id`, `claim_id`, `action`, `previous_value`, `new_value`, `performed_by`, `reason`, `timestamp`.

**claim_submissions:** `id`, `claim_id`, `submission_key`, `submission_status`, `core_reference`, `attempt_count`, `last_error`.

Also track policy versions, exact ruleset hashes, processing runs, job retries and evaluator output.

---

## 9. Five-day development plan

### Day 1: dataset, policy discovery and foundation

- Obtain and inspect the **60 claims**, **3 policy PDFs**, **20 gold claims**.
- Inventory image/file types, quality, scan/handwriting, duplicates and file structure.
- Read policies; identify rules, coverage applicability, exceptions and deduction order.
- Examine gold-set schema and establish baseline metrics.
- Scaffold FastAPI, PostgreSQL, Redis, Celery and Next.js.
- Build multi-file upload and persistent claim `queued` status.
- Implement evaluator POST and status GET contract early.

**Deliverable:** Claim uploads reliably enter an asynchronous pipeline and show progress.

### Day 2: structured extraction

- Render PDFs to pages and classify pages separately.
- Try native text extraction, fallback to OCR/vision on scans.
- Extract names, ages, hospitalizations, diagnoses, totals and itemized expenses.
- Normalize dates and amounts; validate Pydantic schema.
- Store source document/page/coordinates and extraction confidence.
- Handle unreadable pages with explicit failure/review flow.
- Test against sampled claims and gold fields.

**Deliverable:** Claim detail screen displays normalized extracted facts linked to source pages.

### Day 3: policy reasoning, rules and fraud

- Index policy clauses with citations.
- Implement deterministic cap, proportional deduction, co-pay, waiting period, sub-limit and non-payable functions.
- Verify rule order, rounding, exceptions and per-line explanations.
- Implement four mandatory fraud/quality checks.
- Evaluate decisions, payable amount errors, coverage of fields, fraud false positives.

**Deliverable:** Fully explained payable amount and fraud flags for test claims.

### Day 4: officer UI and core integration

- Build queue, evidence viewer, source highlights, deductions and metrics UI.
- Make approve/request/override action flow and log overrides.
- Implement SOAP sessions, refresh, bounded retries, idempotency and reconciliation.
- Simulate expired sessions, duplicate sends and timeouts.
- Keep the core integration replaceable to allow local tests.

**Deliverable:** An officer reviews a recommended decision and can submit/reconcile it.

### Day 5: change request, evals, docs, deployment

- Receive exact portal change request (new claim type + co-pay rule).
- Add new type via schema/strategy and update versioned rule configuration.
- Add/change regression cases, results and `CHANGELOG.md`.
- Harden evaluation hook, test clean install and deployment.
- Write architecture, data residency, rollout, risks and README.
- Record reproducible metrics and prepare end-to-end demo.

**Deliverable:** Deployed, testable application with changed requirements and documented evidence.

### Scope prioritization

The extraction (18 points) and adjudication (20 points) categories together make up **38/100** base points. Make the automated API and the correct money calculation work before over-polishing the UI. Bonus work comes after mandatory functionality: Docker Compose, grounded officer chat, handwritten Hindi recognition.

---

## 10. Pilot, discovery and data residency

### Discovery questions

- Which claim types and documents occur most often?
- What document validation and manual exception paths exist?
- Who approves overrides and high-value claims?
- Which policy rules are disputed most often?
- Which statuses and operations exist in the SOAP core service?
- What are current throughput, workload peaks and case mix?
- What authentication, access controls, logs and retention policies are required?

### Pilot rollout

Use **five claims officers** in a controlled advisory-mode pilot; initially AI recommends and officers retain final authority. Compare to the four-day existing turnaround baseline. Track:
- Throughput and turnaround time by claim category.
- Time spent reading documents and revising extracted fields.
- Distribution of payable amount and decision discrepancies.
- Human overrides and reasons.
- Fraction of deductions with complete clause and document evidence.
- Fraud-signaling precision/recall.
- SOAP submission and reconciliation reliability.
- Cost and latency by stage.

Suggested goals include 100% logged overrides and 100% deductions explainable, with zero unreviewed critical financial errors. Treat these as **proposed pilot targets**, not data demonstrated by the brief.

### Residency and privacy

The client explicitly requires **claim data to remain in India**. Host application, database, file store, queue, backups, logs, OCR/LLM inference and operational processing in approved India-resident infrastructure. Do not send real claim contents to an unapproved foreign model API; verify vendor subprocessors, logging, telemetry and retention. Use encryption, least-privilege access, secret management, retention/deletion policy and sanitized logs.

For legal/privacy background, the Government of India has published the Digital Personal Data Protection Rules, 2025. Verify the precise applicable compliance requirements with the client’s security/legal team. Source: [PIB government explanation](https://pib.gov.in/PressReleaseIframePage.aspx?PRID=2190014&lang=2).

---

## 11. Evaluation metrics, formulas and tests

### Field-level F1

Define per-field normalization/equivalence rules and calculate precision and recall; `F1 = 2PR/(P+R)`.

### Decision accuracy

`correct_decision_predictions / total_gold_claims`. Illustration: 17/20 = **85%** (not an observed score).

### Payable amount error

For gold amount `G_i`, prediction `P_i`: `absolute_error_i = |P_i - G_i|` and `MAE = sum(absolute_error_i)/N`. Illustration: ₹92,000 vs ₹90,000 gives ₹2,000 absolute error.

### Fraud quality

Record true positives, false positives, false negatives, precision and recall for each fraud flag.

### Latency and cost

Track per-stage time: downloads, PDF render, OCR, extraction, policy retrieval, adjudication, fraud and SOAP. Report per-claim OCR/model/token/compute expense in **₹**.

### Essential automated tests

- Multi-file upload with mixed PDFs and photos.
- A PDF containing mixed page categories.
- Unreadable file, retry, durable progress, ultimate `failed` path.
- Missing field → `query`, not invented confidence.
- Room-rent cap and proportional deduction on explicitly eligible lines.
- Co-pay and sub-limit calculations in correct order.
- Waiting-period exceptions and exclusions.
- Decimal rounding and bill reconciliation.
- Exact and near-duplicate bills.
- Impossible dates, total mismatch, name/age mismatch.
- SOAP expired session, slow response, timeout and duplicate-submit prevention.
- Override reason and audit record.
- Evaluation hook schema and all allowed status/decision strings.
- Updated regression cases for the new co-pay/claim type.

---

## 12. Public repository structure

```text
starr-claims-copilot/
├── frontend/
├── backend/
│   ├── api/
│   ├── extraction/
│   ├── adjudication/
│   ├── fraud/
│   ├── policies/
│   ├── integrations/
│   ├── workers/
│   └── database/
├── tests/
│   ├── extraction/
│   ├── adjudication/
│   ├── fraud/
│   └── integration/
├── evals/
├── docs/
│   ├── architecture.md
│   ├── discovery.md
│   ├── rollout.md
│   └── data_residency.md
├── docker-compose.yml
├── .env.example
├── CHANGELOG.md
└── README.md
```

Do not commit health data, credentials, private configuration or unlicensed/unauthorized documents. Follow the explicit timing rule for public repo creation.

---

## 13. Final demonstration plan

1. **Valid claim:** upload, track processing, show extraction, clause and payable amount, approve.
2. **Fraud signal:** upload repeated/tampered invoice, show duplication and evidence without automatically asserting guilt.
3. **Partial payment:** show billed/policy allowed amounts and every line deduction.
4. **Override:** change recommendation with mandatory reason, show audit event.
5. **SOAP resilience:** demonstrate expired session recovery and no duplicate business action.
6. **Change management:** demonstrate new claim type/new co-pay and passing updated tests.

### Three walkthrough answers

**Which decisions stay outside the LLM?** Numeric payout calculations, exact eligibility comparisons, explicit rule enforcement and algorithmic fraud checks are deterministic; LLMs extract language and identify/source policy clauses. This improves reproducibility and financial correctness.

**How can an officer trust a number?** Every source field links to a page/region; every deduction provides billed amount, applicable rule, formula, intermediate values and policy citation. Officer corrections and overrides remain traceable.

**How did you handle the change?** Configurable, versioned rules and a modular claim-type schema permit new co-pay and claim-type behavior without rewriting the pipeline; changelog and regression tests document it.

---

## 14. Key implementation advice

Build **one thin, end-to-end vertical slice first**:

**Upload bill → extract structured amounts → retrieve one verified clause → calculate by code → show amount and source evidence → return the exact evaluator JSON.**

Then expand to mixed documents, more rules, fraud, workbench, full SOAP integration, evaluations and change support.

**Do not start with a chat interface or visual polish.** The hidden evaluator and correctness of financial decisions should drive development.

### Important unresolved facts

- The supplied ZIP was not inspected in the original explanation, so actual folder names, policy clauses, gold-set schema and field values must be verified from files.
- SOAP operations/WSDL and exact mapping must be confirmed from sandbox.
- The exact Dec 23 change request is not in the brief, so its behavior cannot be predetermined.
- Sample amounts and rules above are constructed examples and must **not** be mistaken for the real policies.

---

## 15. Before you submit: required submission checklist (additional user instructions)

> **These are explicit submission requirements provided after the original brief. Treat them as mandatory, not optional suggestions.**

- [ ] **Public GitHub repository:** Verify the repository is publicly accessible. Its creation must still comply with the original brief: **created after the brief unlocks**.
- [ ] **Commits across the five days:** Keep genuine, meaningful commits documenting progress on multiple days. Do not fabricate commit dates or history.
- [ ] **No secrets anywhere in the repository or Git history:** Keep API keys, SOAP credentials, tokens, `.env` files, private configuration, patient data and deployment secrets out of tracked content. Check **all commits**, not just the current files. If a secret was exposed, revoke/rotate it and clean the history before publishing.
- [ ] **Live deployment works incognito:** Test the public live URL in a new private/incognito window, including initial page load, login with supplied test credentials, document submission, processing status and result inspection.
- [ ] **`README.md` is complete:** Include setup and run instructions; reference `.env.example`; document test logins without private secrets; list feature status (working/partial/not implemented); and add an **AI usage log** describing which AI tools/models assisted development, for what purpose, and what was human-verified.
- [ ] **`.env.example` is included:** Document every required environment variable using safe placeholder values only. Never include real credentials, even sandbox credentials, in the repository.
- [ ] **`ARCHITECTURE.md` is complete:** Include a readable system diagram, data model/schema, component boundaries, data-residency design, and architectural trade-offs (why deterministic math versus LLM, job queue choice, SOAP retry/idempotency design, reliability and cost considerations).
- [ ] **Required endpoints and tool names are unchanged:** Preserve the original evaluation hook and exact spellings, especially `POST /api/eval/claims`, the `status_url` response and the GET status/result schema. Preserve any required tool names supplied by the evaluator/portal exactly; do not rename them for convenience.

### Final validation sequence

1. Run repository secret scanning across files and history and fix any detections.
2. Review commit history to verify work is traceable across the five-day period.
3. From a clean checkout, follow `README.md` verbatim and validate `.env.example`.
4. Run unit, integration, contract, gold-set and change-request regression tests.
5. In a private browser window, open the live link and exercise the officer workflow.
6. Send an evaluator-style claim to `POST /api/eval/claims`, poll the returned `status_url`, and validate status/decision strings and exact field names.
7. Check `ARCHITECTURE.md`, README feature status, AI usage log and changelog against implemented behavior.
8. Confirm repository visibility and deployment stability before submission.

### Requirement provenance

All items in this Section 15 come from the **additional pre-submission instructions**. They extend the original assignment; they do not replace the requirements above.
