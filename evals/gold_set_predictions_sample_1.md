# Gold-Set Prediction Evaluation

This is a measured baseline from the current extraction/adjudication pipeline, not a claim of production accuracy.

## Summary

- Gold claims: 1
- Predictions: 1
- Processing errors: 0
- Decision accuracy: 0.0
- Payable MAE: ₹0.0
- Unresolved gold decision conflicts (flagged, not changed): ['CLM001']

## Field Metrics

| Field | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| patient_name | 1 | 1.0000 | 1.0000 | 1.0000 |
| admission_date | 1 | 1.0000 | 1.0000 | 1.0000 |
| discharge_date | 1 | 1.0000 | 1.0000 | 1.0000 |
| diagnosis | 1 | 1.0000 | 1.0000 | 1.0000 |
| total_billed | 1 | 1.0000 | 1.0000 | 1.0000 |

## Per-Claim Differences

| Claim | Decision | Gold payable | Predicted payable | Abs. error | Field mismatches |
|---|---|---:|---:|---:|---|
| CLM001 | partial (gold: approve) | 51300.00 | 51300.0 | 0.0 | — |

## Metric Notes

- Normalized exact-match micro precision/recall/F1 per field; mismatches count as one false positive and one false negative.
- Mean absolute error in claim currency units over claims with a numeric prediction.
- Flagged only; gold labels are not silently changed. The evaluator brief defines approve as full payment, but CLM001 has a gold payable below its billed total.
