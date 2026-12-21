# Policy Discovery

The following rules are transcribed from the three supplied policy wordings.

## STH_SMART_HEALTH

Source: `smart_policy_wording.pdf` (1 pages)

### Machine-readable rules

```json
{
  "initial_waiting_period_days": 30,
  "specific_waiting_period_months": 24,
  "specific_waiting_categories": [
    "cataract",
    "inguinal hernia",
    "knee replacement",
    "hysterectomy",
    "kidney stones"
  ],
  "non_payable_items": [
    "admission kit",
    "toiletries",
    "attendant charges",
    "documentation charges",
    "gloves",
    "diet charges for attendant",
    "telephone charges",
    "cosmetic charges"
  ],
  "deduction_order": [
    "waiting_period_and_exclusions",
    "non_payable_items",
    "room_rent_and_proportionate_deduction",
    "cataract_sub_limit",
    "co_pay"
  ],
  "room_rent_normal_limit": "1% of sum insured per day",
  "room_rent_icu_limit": "2% of sum insured per day",
  "cataract_sub_limit_per_eye": 40000,
  "co_pay": {
    "percentage": 10,
    "applies_when": "insured age 61 or above at admission"
  }
}
```

### Clauses

- **Clause 1.1**, page(s): 1 — Hospitalisation means admission for at least 24 consecutive hours, except day care procedures listed in Annexure II.
- **Clause 1.2**, page(s): 1 — Network hospital means a hospital empanelled with Starr Health.
- **Clause 1.3**, page(s): 1 — Sum insured is the maximum amount payable in a policy year.
- **Clause 2.1**, page(s): 1 — In-patient treatment: room rent, nursing, doctor and surgeon fees, OT charges, medicines, implants, consumables and diagnostics incurred during hospitalisation, subject to the limits in Section 4.
- **Clause 3.1**, page(s): 1 — Initial waiting period. Expenses for any illness contracted within 30 days of the first policy start date are not payable. This does not apply to accidents.
- **Clause 3.2**, page(s): 1 — Specific waiting period. Treatment of cataract, inguinal hernia, knee replacement, hysterectomy and kidney stones is payable only after 24 months of continuous coverage from the first policy start date.
- **Clause 4.1**, page(s): 1 — Room rent limit. Room rent is payable up to 1% of the sum insured per day for a normal room and 2% of the sum insured per day for ICU.
- **Clause 4.2**, page(s): 1 — Proportionate deduction. If the insured stays in a room with rent above the limit in 4.1, room rent is paid up to the limit, and nursing charges, doctor visit charges, surgeon fees, anaesthetist fees and OT charges are paid in the same proportion as the room rent limit bears to the room rent actually charged. Pharmacy, implants, consumables and diagnostics are not reduced.
- **Clause 4.3**, page(s): 1 — Cataract sub-limit. Cataract surgery is paid up to INR 40,000 per eye, inclusive of all charges, after other deductions.
- **Clause 5.1**, page(s): 1 — Non-payable items. The following are not payable: admission kit, toiletries, attendant charges, documentation charges, gloves, diet charges for attendant, telephone charges, cosmetic charges.
- **Clause 5.2**, page(s): 1 — Cosmetic treatment, self-inflicted injury and treatment outside India are excluded.
- **Clause 6.1**, page(s): 1 — A co-payment of 10% applies when the insured person is aged 61 or above at admission, after all other deductions and sub-limits.
- **Clause 7.1**, page(s): 1 — Submit the final bill, discharge summary, prescriptions, investigation reports and the member ID within 30 days of discharge.
- **Clause 7.2**, page(s): 1 — The company may seek further documents.
- **Clause 7.3**, page(s): 1 — Payment is made within 30 days of the last document.
- **Clause 7.4**, page(s): 1 — Fraud and misrepresentation. Claims supported by duplicate, altered or inconsistent documents will be investigated and may be denied.

## STH_FAMILY_FLOATER

Source: `family_policy_wording.pdf` (1 pages)

### Machine-readable rules

```json
{
  "initial_waiting_period_days": 30,
  "specific_waiting_period_months": 24,
  "specific_waiting_categories": [
    "cataract",
    "inguinal hernia",
    "knee replacement",
    "hysterectomy",
    "kidney stones"
  ],
  "non_payable_items": [
    "admission kit",
    "toiletries",
    "attendant charges",
    "documentation charges",
    "gloves",
    "diet charges for attendant",
    "telephone charges",
    "cosmetic charges"
  ],
  "deduction_order": [
    "waiting_period_and_exclusions",
    "non_payable_items",
    "room_rent_and_proportionate_deduction",
    "cataract_sub_limit",
    "co_pay"
  ],
  "room_rent_normal_limit": 6000,
  "room_rent_normal_limit_unit": "INR per day",
  "room_rent_icu_limit": 12000,
  "room_rent_icu_limit_unit": "INR per day",
  "cataract_sub_limit_per_eye": 35000,
  "co_pay": {
    "percentage": 0,
    "applies_when": "never"
  }
}
```

### Clauses

- **Clause 1.1**, page(s): 1 — Hospitalisation means admission for at least 24 consecutive hours, except day care procedures listed in Annexure II.
- **Clause 1.2**, page(s): 1 — Network hospital means a hospital empanelled with Starr Health.
- **Clause 1.3**, page(s): 1 — Sum insured is the maximum amount payable in a policy year.
- **Clause 2.1**, page(s): 1 — In-patient treatment: room rent, nursing, doctor and surgeon fees, OT charges, medicines, implants, consumables and diagnostics incurred during hospitalisation, subject to the limits in Section 4.
- **Clause 3.1**, page(s): 1 — Initial waiting period. Expenses for any illness contracted within 30 days of the first policy start date are not payable. This does not apply to accidents.
- **Clause 3.2**, page(s): 1 — Specific waiting period. Treatment of cataract, inguinal hernia, knee replacement, hysterectomy and kidney stones is payable only after 24 months of continuous coverage from the first policy start date.
- **Clause 4.1**, page(s): 1 — Room rent limit. Room rent is payable up to INR 6,000 per day for a normal room and INR 12,000 per day for ICU.
- **Clause 4.2**, page(s): 1 — Proportionate deduction. If the insured stays in a room with rent above the limit in 4.1, room rent is paid up to the limit, and nursing charges, doctor visit charges, surgeon fees, anaesthetist fees and OT charges are paid in the same proportion as the room rent limit bears to the room rent actually charged. Pharmacy, implants, consumables and diagnostics are not reduced.
- **Clause 4.3**, page(s): 1 — Cataract sub-limit. Cataract surgery is paid up to INR 35,000 per eye, inclusive of all charges, after other deductions.
- **Clause 5.1**, page(s): 1 — Non-payable items. The following are not payable: admission kit, toiletries, attendant charges, documentation charges, gloves, diet charges for attendant, telephone charges, cosmetic charges.
- **Clause 5.2**, page(s): 1 — Cosmetic treatment, self-inflicted injury and treatment outside India are excluded.
- **Clause 6.1**, page(s): 1 — No co-payment applies.
- **Clause 7.1**, page(s): 1 — Submit the final bill, discharge summary, prescriptions, investigation reports and the member ID within 30 days of discharge.
- **Clause 7.2**, page(s): 1 — The company may seek further documents.
- **Clause 7.3**, page(s): 1 — Payment is made within 30 days of the last document.
- **Clause 7.4**, page(s): 1 — Fraud and misrepresentation. Claims supported by duplicate, altered or inconsistent documents will be investigated and may be denied.

## STH_SENIOR_CARE

Source: `senior_policy_wording.pdf` (1 pages)

### Machine-readable rules

```json
{
  "initial_waiting_period_days": 30,
  "specific_waiting_period_months": 24,
  "specific_waiting_categories": [
    "cataract",
    "inguinal hernia",
    "knee replacement",
    "hysterectomy",
    "kidney stones"
  ],
  "non_payable_items": [
    "admission kit",
    "toiletries",
    "attendant charges",
    "documentation charges",
    "gloves",
    "diet charges for attendant",
    "telephone charges",
    "cosmetic charges"
  ],
  "deduction_order": [
    "waiting_period_and_exclusions",
    "non_payable_items",
    "room_rent_and_proportionate_deduction",
    "cataract_sub_limit",
    "co_pay"
  ],
  "room_rent_normal_limit": 5000,
  "room_rent_normal_limit_unit": "INR per day",
  "room_rent_icu_limit": 10000,
  "room_rent_icu_limit_unit": "INR per day",
  "cataract_sub_limit_per_eye": 30000,
  "co_pay": {
    "percentage": 20,
    "applies_when": "every admissible claim"
  }
}
```

### Clauses

- **Clause 1.1**, page(s): 1 — Hospitalisation means admission for at least 24 consecutive hours, except day care procedures listed in Annexure II.
- **Clause 1.2**, page(s): 1 — Network hospital means a hospital empanelled with Starr Health.
- **Clause 1.3**, page(s): 1 — Sum insured is the maximum amount payable in a policy year.
- **Clause 2.1**, page(s): 1 — In-patient treatment: room rent, nursing, doctor and surgeon fees, OT charges, medicines, implants, consumables and diagnostics incurred during hospitalisation, subject to the limits in Section 4.
- **Clause 3.1**, page(s): 1 — Initial waiting period. Expenses for any illness contracted within 30 days of the first policy start date are not payable. This does not apply to accidents.
- **Clause 3.2**, page(s): 1 — Specific waiting period. Treatment of cataract, inguinal hernia, knee replacement, hysterectomy and kidney stones is payable only after 24 months of continuous coverage from the first policy start date.
- **Clause 4.1**, page(s): 1 — Room rent limit. Room rent is payable up to INR 5,000 per day for a normal room and INR 10,000 per day for ICU.
- **Clause 4.2**, page(s): 1 — Proportionate deduction. If the insured stays in a room with rent above the limit in 4.1, room rent is paid up to the limit, and nursing charges, doctor visit charges, surgeon fees, anaesthetist fees and OT charges are paid in the same proportion as the room rent limit bears to the room rent actually charged. Pharmacy, implants, consumables and diagnostics are not reduced.
- **Clause 4.3**, page(s): 1 — Cataract sub-limit. Cataract surgery is paid up to INR 30,000 per eye, inclusive of all charges, after other deductions.
- **Clause 5.1**, page(s): 1 — Non-payable items. The following are not payable: admission kit, toiletries, attendant charges, documentation charges, gloves, diet charges for attendant, telephone charges, cosmetic charges.
- **Clause 5.2**, page(s): 1 — Cosmetic treatment, self-inflicted injury and treatment outside India are excluded.
- **Clause 6.1**, page(s): 1 — A co-payment of 20% applies to every admissible claim, after all other deductions and sub-limits.
- **Clause 7.1**, page(s): 1 — Submit the final bill, discharge summary, prescriptions, investigation reports and the member ID within 30 days of discharge.
- **Clause 7.2**, page(s): 1 — The company may seek further documents.
- **Clause 7.3**, page(s): 1 — Payment is made within 30 days of the last document.
- **Clause 7.4**, page(s): 1 — Fraud and misrepresentation. Claims supported by duplicate, altered or inconsistent documents will be investigated and may be denied.

