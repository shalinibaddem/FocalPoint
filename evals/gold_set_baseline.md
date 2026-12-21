# Gold-Set Baseline

## Integrity Summary

- **gold_count:** 20
- **unique_gold_claim_count:** 20
- **duplicate_gold_ids:** []
- **missing_index_entries:** []
- **missing_claim_directories:** []
- **missing_claim_files:** []
- **invalid_decisions:** []
- **invalid_payable_amounts:** []
- **field_coverage:** {'patient_name': 20, 'admission_date': 20, 'discharge_date': 20, 'diagnosis': 20, 'total_billed': 20}
- **decision_distribution:** {'approve': 6, 'partial': 12, 'query': 2}
- **policy_number_distribution:** {'STH2400074': 1, 'STH2400222': 1, 'STH2400518': 1, 'STH2400555': 1, 'STH2400814': 1, 'STH2400962': 1, 'STH2401147': 1, 'STH2401221': 1, 'STH2401443': 1, 'STH2401591': 1, 'STH2401702': 1, 'STH2401776': 1, 'STH2401961': 1, 'STH2402072': 1, 'STH2402368': 1, 'STH2402405': 1, 'STH2402479': 1, 'STH2402516': 1, 'STH2402775': 1, 'STH2402960': 1}
- **payable_amount_min:** 24000
- **payable_amount_max:** 131400
- **payable_amount_mean:** 57450.75
- **model_baseline_decision_accuracy:** None
- **model_baseline_payable_mae:** None
- **model_baseline_field_f1:** None

## Metric Definitions

- **Decision accuracy:** correct predictions divided by 20 gold claims
- **Payable MAE:** mean absolute difference in rupees
- **Field F1:** normalized exact-match precision and recall by field

## Baseline Status

Gold-set integrity is established. Model accuracy, MAE and field F1 will be calculated after extraction and adjudication produce predictions.
