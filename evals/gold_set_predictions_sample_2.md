# Gold-Set Prediction Evaluation

This is a measured extraction-only baseline. The script calls `extract_from_paths` directly and does not use SOAP policy context or validate policy adjudication.

## Summary

- Gold claims: 2
- Predictions: 2
- Prediction coverage: 1.0
- Processing errors: 0
- Decision accuracy: 0.5
- Payable MAE: ₹900.0 (numeric predictions: 2/2; coverage: 1.0)
- Unresolved gold decision conflicts (flagged, not changed): ['CLM001']

## Field Metrics

| Field | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| patient_name | 2 | 1.0000 | 0.5000 | 0.6667 |
| admission_date | 2 | 1.0000 | 1.0000 | 1.0000 |
| discharge_date | 2 | 1.0000 | 1.0000 | 1.0000 |
| diagnosis | 2 | 1.0000 | 1.0000 | 1.0000 |
| total_billed | 2 | 1.0000 | 1.0000 | 1.0000 |

## Per-Claim Differences

| Claim | Decision | Gold payable | Predicted payable | Abs. error | Field mismatches |
|---|---|---:|---:|---:|---|
| CLM001 | partial (gold: approve) | 51300.00 | 51300.0 | 0.0 | — |
| CLM002 | partial (gold: partial) | 29900.00 | 31700.0 | 1800.0 | patient_name |

## Metric Notes

- This evaluator invokes extract_from_paths directly; it does not fetch SOAP policy context or run backend.app.adjudication.adjudicate_claim.
- Normalized exact-match micro precision/recall/F1 per field; mismatches count as one false positive and one false negative.
- Mean absolute error in claim currency units over claims with a numeric prediction.
- Flagged only; gold labels are not silently changed. The evaluator brief defines approve as full payment, but CLM001 has a gold payable below its billed total.
