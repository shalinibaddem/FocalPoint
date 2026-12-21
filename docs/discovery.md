# Day 1 Discovery

## Dataset

The supplied claims pack contains 60 indexed claims and 286 files:

- 144 PDFs and 142 JPGs
- 144 PDF pages; all PDFs are scanned or text-sparse
- 20 gold claims, with every required field present
- No exact duplicate file hashes
- 2,094 image near-duplicate candidates requiring visual confirmation

Machine-readable details are in `evals/dataset_inventory.json` and the readable summary is in `evals/dataset_inventory.md`.

## Policy Wording

Only the supplied policy PDFs were used. The versioned discovery is in `evals/policy_discovery.json`.

Key source-grounded rules:

- Initial waiting period: 30 days; specific waiting period: 24 months
- Room-rent limits and proportional deduction: clauses 4.1 and 4.2
- Cataract sub-limits differ by plan
- Clause 5.1 identifies non-payable items
- Smart co-pay: 10% for insured age 61+
- Senior co-pay: 20% on every admissible claim
- Family: no co-pay
- Fraud/misrepresentation: clause 7.4
- Rule order: waiting/exclusions, non-payables, room-rent/proportional deduction, cataract sub-limit, then co-pay

## SOAP Sandbox

The SOAP discovery, operation contract and session behavior are documented in `docs/soap_discovery.md`. Credentials are supplied only through `SOAP_USERNAME` and `SOAP_PASSWORD` environment variables.

## Gold Baseline

The gold set covers 20 claims:

- 6 approve
- 12 partial
- 2 query
- Payable range: ₹24,000–₹131,400
- Mean payable: ₹57,450.75
- All five required fields have 20/20 coverage

Field F1, decision accuracy and payable MAE remain pending the extraction and adjudication pipeline. Definitions are in `evals/gold_set_baseline.json`.
