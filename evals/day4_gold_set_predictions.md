# Gold-Set Prediction Evaluation

This is a measured extraction-only baseline. The script calls `extract_from_paths` directly and does not use SOAP policy context or validate policy adjudication.

## Summary

- Gold claims: 20
- Predictions: 20
- Prediction coverage: 1.0
- Processing errors: 0
- Decision accuracy: 0.35
- Payable MAE: ₹37633.35 (numeric predictions: 20/20; coverage: 1.0)
- Unresolved gold decision conflicts (flagged, not changed): ['CLM001', 'CLM004', 'CLM006', 'CLM007', 'CLM011', 'CLM017']

## Field Metrics

| Field | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| patient_name | 20 | 0.7273 | 0.4000 | 0.5161 |
| admission_date | 20 | 0.8500 | 0.8500 | 0.8500 |
| discharge_date | 20 | 0.9500 | 0.9500 | 0.9500 |
| diagnosis | 20 | 0.6500 | 0.6500 | 0.6500 |
| total_billed | 20 | 1.0000 | 0.7500 | 0.8571 |

## Per-Claim Differences

| Claim | Decision | Gold payable | Predicted payable | Abs. error | Field mismatches |
|---|---|---:|---:|---:|---|
| CLM001 | partial (gold: approve) | 51300.00 | 51300.0 | 0.0 | — |
| CLM002 | partial (gold: partial) | 29900.00 | 31700.0 | 1800.0 | patient_name |
| CLM003 | approve (gold: partial) | 83767.00 | 139300.0 | 55533.0 | patient_name |
| CLM004 | approve (gold: approve) | 35700.00 | 35950.0 | 250.0 | — |
| CLM005 | query (gold: partial) | 33733.00 | 0.0 | 33733.0 | patient_name, admission_date, diagnosis, total_billed |
| CLM006 | query (gold: approve) | 84400.00 | 0.0 | 84400.0 | patient_name, total_billed |
| CLM007 | partial (gold: approve) | 83900.00 | 84300.0 | 400.0 | patient_name |
| CLM008 | query (gold: query) | 43743.00 | 0.0 | 43743.0 | patient_name, total_billed |
| CLM009 | approve (gold: partial) | 100080.00 | 125700.0 | 25620.0 | patient_name, diagnosis |
| CLM010 | query (gold: partial) | 44145.00 | 0.0 | 44145.0 | patient_name, total_billed |
| CLM011 | approve (gold: approve) | 114500.00 | 114750.0 | 250.0 | patient_name |
| CLM012 | approve (gold: partial) | 40000.00 | 107800.0 | 67800.0 | patient_name, admission_date, diagnosis |
| CLM013 | partial (gold: partial) | 24000.00 | 83900.0 | 59900.0 | — |
| CLM014 | approve (gold: partial) | 56080.00 | 70500.0 | 14420.0 | diagnosis |
| CLM015 | query (gold: partial) | 59845.00 | 0.0 | 59845.0 | diagnosis, total_billed |
| CLM016 | approve (gold: query) | 40000.00 | 139250.0 | 99250.0 | patient_name, discharge_date |
| CLM017 | approve (gold: approve) | 131400.00 | 133450.0 | 2050.0 | admission_date, diagnosis |
| CLM018 | partial (gold: partial) | 24000.00 | 109900.0 | 85900.0 | — |
| CLM019 | approve (gold: partial) | 33522.00 | 45150.0 | 11628.0 | diagnosis |
| CLM020 | approve (gold: partial) | 35000.00 | 97000.0 | 62000.0 | patient_name |

## Metric Notes

- This evaluator invokes extract_from_paths directly; it does not fetch SOAP policy context or run backend.app.adjudication.adjudicate_claim.
- Normalized exact-match micro precision/recall/F1 per field; mismatches count as one false positive and one false negative.
- Mean absolute error in claim currency units over claims with a numeric prediction.
- Flagged only; gold labels are not silently changed. The evaluator brief defines approve as full payment, but CLM001 has a gold payable below its billed total.
