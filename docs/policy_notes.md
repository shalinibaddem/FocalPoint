# Policy and Gold-Set Notes

## Policy Versioning

A policy configuration must be stored and reviewed together with its source PDF and extracted clause map. Proposed policy IDs:

- `STH_SMART_HEALTH`
- `STH_FAMILY_FLOATER`
- `STH_SENIOR_CARE`

Clause data is captured in `evals/policy_discovery.json` and summarized in `evals/policy_discovery.md`.

## Gold-Set Use

The gold set is the validation label set for the first 20 claims. It should not be used as proof of source-document extraction accuracy beyond fields explicitly present in `gold_set_20.json`.

For each model or pipeline change:

1. Reproduce the baseline reports.
2. Run the extraction/evaluation pipeline.
3. Record field F1, decision accuracy and payable MAE.
4. Preserve per-claim diffs and error analysis.
5. Re-run SOAP unit tests and API contract tests.
