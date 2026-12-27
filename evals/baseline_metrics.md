# Baseline Metrics Report

## Gold-Set Integrity

- Claims: 20
- Decision distribution: 6 approve, 12 partial, 2 query
- Payable range: ₹24,000–₹131,400
- Mean payable: ₹57,450.75
- Patient name coverage: 20/20
- Admission date coverage: 20/20
- Discharge date coverage: 20/20
- Diagnosis coverage: 20/20
- Total billed coverage: 20/20

## Evaluation Metrics

| Metric | Current Baseline | Method |
|---|---:|---|
| Field F1 | Pending | Exact normalized match for each required extraction field |
| Decision accuracy | Pending | Correct predictions / 20 gold claims |
| Payable MAE | Pending | Mean absolute predicted-versus-gold payable amount |
| Evaluation-hook latency | Recorded per claim | Queue wait, document storage, extraction, policy lookup/adjudication, total worker, and submission-to-ready durations are included in each completed claim's `adjudication.processing_metrics`; aggregate baseline report remains pending |

## Scope Note

Gold outputs are labels for the supplied 20 claims. They are not evidence that every extraction value is explicitly printed in source documents. Model metrics must compare extraction and adjudication predictions only after the pipeline produces those outputs.

Machine-readable baseline: `evals/gold_set_baseline.json`.
