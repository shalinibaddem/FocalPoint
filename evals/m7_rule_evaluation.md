# M7 Rules Evaluation

Five synthetic, authored rule-evaluation cases. Before runs the same policy adjudicator with admission dates shifted to 2026 and the network adjustment disabled; after runs with 2027 dates and supplied network status. This is a deterministic rules regression set, not the extraction-only 20-claim gold-set metric.

## Summary

- Authored cases: 5
- Expected payable matches after change: 5/5
- Expected type/decision/payable rule matches after change: 5/5
- Before payable total / mean: ₹128800.00 / ₹25760.00
- After payable total / mean: ₹163500.00 / ₹32700.00
- Claim types before: {'inpatient': 5, 'daycare': 0}
- Claim types after: {'inpatient': 2, 'daycare': 3}

## Case results

| Case | Scenario | Before type / payable | After type / payable | Expected type / decision / payable | Match |
|---|---|---:|---:|---:|---:|
| M7-01 | same-day dialysis day-care; room cap and proportionate deduction removed | inpatient / ₹7000.00 | daycare / ₹35000.00 | daycare / partial / ₹35000.00 | yes |
| M7-02 | explicit day-care chemotherapy; room cap and proportionate deduction removed | inpatient / ₹27000.00 | daycare / ₹30000.00 | daycare / approve / ₹30000.00 | yes |
| M7-03 | non-network hospital co-pay | inpatient / ₹50000.00 | inpatient / ₹42500.00 | inpatient / partial / ₹42500.00 | yes |
| M7-04 | Senior 20% plus non-network 15%, combined cap at 30% | inpatient / ₹40000.00 | inpatient / ₹35000.00 | inpatient / partial / ₹35000.00 | yes |
| M7-05 | same-day day-care plus Senior non-network co-pay | inpatient / ₹4800.00 | daycare / ₹21000.00 | daycare / partial / ₹21000.00 | yes |
