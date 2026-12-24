# Day 5 Adjudication Case Coverage

These deterministic regression cases use the supplied policy wording transcribed in `policy_discovery.json`. They verify rule arithmetic and citations through `tests/test_adjudication.py`; they are not an independently labeled production claims set and do not establish adjudication accuracy on the 20-claim extraction gold set.

| Case | Policy-grounded input and expected behavior | Verified by |
|---|---|---|
| Family room cap and proportional charges | Two inclusive days at ₹6,000/day cap a ₹18,000 room line at ₹12,000. Nursing ₹3,000 is reduced by the same 2/3 ratio to ₹2,000; pharmacy ₹4,000 is not reduced. | `test_family_floater_room_proration_and_non_payable_are_cited`; clauses 4.1, 4.2 |
| Non-payable item | Gloves are reduced to ₹0 with a clause 5.1 citation. | `test_family_floater_room_proration_and_non_payable_are_cited`; clause 5.1 |
| Senior co-payment order | A Senior Care case applies the policy's 20% co-payment after other adjustments, leaving ₹12,000 from ₹15,000 eligible charges. | `test_senior_care_copay_applies_after_other_adjustments`; clause 6.1 |
| Smart Health age rule | Age 60 at admission results in 10% co-payment; missing age routes the case to `query`. | `test_smart_health_copay_uses_age_at_admission`, `test_smart_health_copay_requires_age_and_waiting_period_facts`; clause 6.1 |
| Cataract both-eye sub-limit | Family Floater's ₹35,000 per-eye cap allows ₹70,000 for explicit bilateral surgery from ₹80,000. | `test_cataract_sub_limit_counts_both_eyes_after_other_deductions`; clause 4.3 |
| Specific waiting period | Cataract inside the discovered 24-month period routes to officer review. | `test_specific_waiting_period_routes_to_query`; clause 3.2 |
| ICU cap and related charges | Family Floater's ₹12,000/day ICU cap over two inclusive days allows ₹24,000 room rent and proportionally reduces nursing; diagnostics remain unreduced. | `test_icu_room_cap_uses_inclusive_hospitalization_days_and_prorates_related_lines`; clauses 4.1, 4.2 |
| Missing facts and unknown plan | Missing sum insured for a percentage-based room cap, or an unknown plan, routes to `query` rather than guessing. | `test_missing_sum_insured_routes_room_claim_to_query`, `test_unknown_plan_is_not_guessed` |

The full local regression suite passed after the Day 5 extraction changes. The exact new M7/M7b behavior is not represented here because its portal specification and expected cases were not supplied in the repository.
