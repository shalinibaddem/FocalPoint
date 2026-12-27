from dataclasses import dataclass
from decimal import Decimal

from backend.app.adjudication import adjudicate_claim, classify_claim_type
from backend.app.extraction import _extract_line_items, _fraud_signals
from backend.app.models import PageExtraction


@dataclass
class PolicyContext:
    plan: str = "FAMILY"
    age: int = 45
    sum_insured: Decimal = Decimal("500000")
    first_policy_start_date: str = "2022-01-01"
    date_of_birth: str | None = None


def adjudicate(context: PolicyContext, line_items: list[dict], diagnosis: str = "Dengue fever") -> dict:
    return adjudicate_claim(
        policy_context=context,
        fields={
            "admission_date": "2026-01-01",
            "discharge_date": "2026-01-02",
            "diagnosis": diagnosis,
            "total_billed": sum((Decimal(str(item["amount"])) for item in line_items), Decimal("0")),
        },
        line_items=line_items,
        page_texts=["Normal room"],
    )


def item(description: str, amount: str) -> dict:
    return {"description": description, "amount": Decimal(amount), "source": {"source_file": "bill.pdf", "page": 1}}


def test_family_floater_room_proration_and_non_payable_are_cited() -> None:
    result = adjudicate(PolicyContext(), [
        item("Room Charges", "18000"),
        item("Nursing Charges", "3000"),
        item("Pharmacy Medicines", "4000"),
        item("Gloves", "100"),
    ])

    by_description = {line["description"]: line for line in result["line_items"]}
    assert result["decision"] == "partial"
    assert result["payable_amount"] == Decimal("18000.00")
    assert by_description["Room Charges"]["payable_amount"] == Decimal("12000.00")
    assert by_description["Nursing Charges"]["payable_amount"] == Decimal("2000.00")
    assert by_description["Pharmacy Medicines"]["payable_amount"] == Decimal("4000.00")
    assert by_description["Gloves"]["payable_amount"] == Decimal("0.00")
    assert by_description["Gloves"]["policy_citation"]["clause_id"] == "5.1"
    assert {citation["clause_id"] for citation in by_description["Nursing Charges"]["policy_citations"]} == {"2.1", "4.2"}


def test_senior_care_copay_applies_after_other_adjustments() -> None:
    context = PolicyContext(plan="SENIOR", age=72)
    result = adjudicate(context, [item("Room Charges", "10000"), item("Medicines", "5000")])

    assert result["payable_amount"] == Decimal("12000.00")
    assert all("20% age-based co-payment" in line["reason"] for line in result["line_items"])
    assert all(line["policy_citation"]["clause_id"] == "6.1" for line in result["line_items"])


def test_smart_health_copay_requires_age_and_waiting_period_facts() -> None:
    context = PolicyContext(plan="SMART", age=None, first_policy_start_date="2025-01-01")
    result = adjudicate(context, [item("Medicines", "1000")])

    assert result["decision"] == "query"
    assert any("Member age" in reason for reason in result["review_reasons"])


def test_smart_health_copay_uses_age_at_admission() -> None:
    context = PolicyContext(plan="SMART", age=60, date_of_birth="1964-12-31")
    context.first_policy_start_date = "2022-01-01"
    result = adjudicate(context, [item("Medicines", "1000")])

    assert result["payable_amount"] == Decimal("900.00")
    assert result["line_items"][0]["policy_citation"]["clause_id"] == "6.1"


def test_specific_waiting_period_routes_to_query() -> None:
    context = PolicyContext(plan="FAMILY", first_policy_start_date="2025-01-01")
    result = adjudicate_claim(
        policy_context=context,
        fields={
            "admission_date": "2026-01-01",
            "discharge_date": "2026-01-03",
            "diagnosis": "Cataract",
            "total_billed": Decimal("50000"),
        },
        line_items=[item("Cataract Surgery", "50000")],
        page_texts=["Left eye cataract"],
    )

    assert result["decision"] == "query"
    assert any("specific waiting period" in reason for reason in result["review_reasons"])


def test_unknown_plan_is_not_guessed() -> None:
    result = adjudicate(PolicyContext(plan="UNRECOGNIZED"), [item("Medicines", "100")])

    assert result["decision"] == "query"
    assert result["policy_id"] is None


def test_fraud_signals_cover_dates_duplicates_totals_and_identity() -> None:
    pages = [
        PageExtraction(source_file="bill.pdf", page=1, document_type="bill", text=(
            "Itemized Bill\nPatient: Alice Wonder\nAge: 35\n"
            "Room Charges | 100\nMedicines | 100\nTOTAL | 500"
        )),
        PageExtraction(source_file="id.jpg", page=1, document_type="id", text="Member: Bob Other\nAge: 40"),
    ]
    lines = _extract_line_items(pages)
    flags, evidence = _fraud_signals(
        pages,
        {"admission_date": "2026-01-03", "discharge_date": "2026-01-01", "total_billed": Decimal("500")},
        lines,
        [{"matching_claim_id": "CLM_OLD", "sha256": "a" * 64}],
    )

    assert set(flags) == {"impossible_dates", "duplicate_bill", "total_mismatch", "name_age_mismatch"}
    assert {item["flag"] for item in evidence} == set(flags)


def test_incomplete_ocr_line_capture_does_not_create_total_mismatch() -> None:
    pages = [PageExtraction(source_file="scan.pdf", page=1, document_type="bill", text="Room Charges | 100")]
    lines = _extract_line_items(pages)

    flags, _ = _fraud_signals(pages, {"total_billed": Decimal("10000")}, lines)

    assert "total_mismatch" not in flags


def test_icu_room_cap_uses_inclusive_hospitalization_days_and_prorates_related_lines() -> None:
    context = PolicyContext()
    result = adjudicate_claim(
        policy_context=context,
        fields={
            "admission_date": "2026-01-01",
            "discharge_date": "2026-01-02",
            "diagnosis": "Pneumonia",
            "total_billed": Decimal("38000"),
        },
        line_items=[item("ICU Room Charges", "30000"), item("Nursing Charges", "5000"),
                    item("Diagnostics", "3000")],
        page_texts=["ICU admission"],
    )

    by_description = {line["description"]: line for line in result["line_items"]}
    assert result["payable_amount"] == Decimal("31000.00")
    assert by_description["ICU Room Charges"]["payable_amount"] == Decimal("24000.00")
    assert by_description["Nursing Charges"]["payable_amount"] == Decimal("4000.00")
    assert by_description["Diagnostics"]["payable_amount"] == Decimal("3000.00")


def test_cataract_sub_limit_counts_both_eyes_after_other_deductions() -> None:
    result = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={
            "admission_date": "2026-01-01",
            "discharge_date": "2026-01-02",
            "diagnosis": "Bilateral cataract",
            "total_billed": Decimal("80000"),
        },
        line_items=[item("Cataract eye surgery", "80000")],
        page_texts=["Procedure performed on both eyes"],
    )

    assert result["decision"] == "partial"
    assert result["payable_amount"] == Decimal("70000.00")
    assert result["line_items"][0]["policy_citation"]["clause_id"] == "4.3"
    assert "2 eye(s)" in result["line_items"][0]["reason"]


def test_missing_sum_insured_routes_room_claim_to_query() -> None:
    context = PolicyContext(plan="SMART", sum_insured=Decimal("0"))
    result = adjudicate(context, [item("Room Charges", "10000")])

    assert result["decision"] == "query"
    assert any("valid sum insured" in reason for reason in result["review_reasons"])


def test_consistent_identity_and_incomplete_bill_do_not_raise_false_flags() -> None:
    pages = [
        PageExtraction(source_file="bill.pdf", page=1, document_type="bill", text=(
            "Patient: Meera Rao\nAge: 41\nRoom Charges | 100"
        )),
        PageExtraction(source_file="id.jpg", page=1, document_type="id", text=(
            "Member: Meera Rao\nAge: 41"
        )),
    ]
    line_items = _extract_line_items(pages)
    flags, evidence = _fraud_signals(
        pages,
        {"admission_date": "2026-01-01", "discharge_date": "2026-01-02", "total_billed": Decimal("10000")},
        line_items,
    )

    assert flags == []
    assert evidence == []


def test_daycare_classification_is_versioned_at_2027_cutoff() -> None:
    assert classify_claim_type(
        {"admission_date": "2026-12-31", "discharge_date": "2026-12-31"},
        ["Day-care procedure"],
    ) == "inpatient"
    assert classify_claim_type(
        {"admission_date": "2027-01-01", "discharge_date": "2027-01-01"},
    ) == "daycare"
    assert classify_claim_type(
        {"admission_date": "2027-01-01", "discharge_date": "2027-01-02"},
        ["Day care procedure"],
    ) == "daycare"
    before = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={"admission_date": "2026-12-31", "discharge_date": "2026-12-31", "diagnosis": "Dialysis"},
        line_items=[item("Dialysis", "1000")],
        page_texts=["Day-care"],
        network=False,
    )
    on_cutoff = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={"admission_date": "2027-01-01", "discharge_date": "2027-01-01", "diagnosis": "Dialysis"},
        line_items=[item("Dialysis", "1000")],
        page_texts=["Day-care"],
        network=False,
    )
    assert before["rule_version"] == "starr-pre-2027"
    assert on_cutoff["rule_version"] == "starr-2027-01-01"
    assert before["payable_amount"] == Decimal("1000.00")
    assert on_cutoff["payable_amount"] == Decimal("850.00")


def test_daycare_skips_room_cap_and_proportionate_deduction_but_keeps_nonpayable() -> None:
    result = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={
            "admission_date": "2027-01-01",
            "discharge_date": "2027-01-01",
            "diagnosis": "Dialysis",
            "total_billed": Decimal("35100"),
        },
        line_items=[item("Room Charges", "30000"), item("Nursing Charges", "5000"), item("Gloves", "100")],
        page_texts=["Day-care dialysis"],
        discharge_summary_texts=["Day-care dialysis treatment completed"],
    )

    by_description = {line["description"]: line for line in result["line_items"]}
    assert result["claim_type"] == "daycare"
    assert result["payable_amount"] == Decimal("35000.00")
    assert by_description["Room Charges"]["payable_amount"] == Decimal("30000.00")
    assert by_description["Nursing Charges"]["payable_amount"] == Decimal("5000.00")
    assert by_description["Gloves"]["payable_amount"] == Decimal("0.00")
    assert "Daycare claim" in result["decision_reason"]
    assert "do not apply" in result["decision_reason"]


def test_daycare_still_applies_cataract_sub_limit() -> None:
    result = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={
            "admission_date": "2027-01-01",
            "discharge_date": "2027-01-01",
            "diagnosis": "Cataract",
            "total_billed": Decimal("50000"),
        },
        line_items=[item("Cataract surgery", "50000")],
        page_texts=["Cataract surgery on left eye"],
    )

    assert result["claim_type"] == "daycare"
    assert result["payable_amount"] == Decimal("35000.00")
    assert result["line_items"][0]["policy_citation"]["clause_id"] == "4.3"


def test_daycare_still_checks_specific_waiting_period() -> None:
    context = PolicyContext(plan="FAMILY", first_policy_start_date="2026-01-01")
    result = adjudicate_claim(
        policy_context=context,
        fields={
            "admission_date": "2027-01-01",
            "discharge_date": "2027-01-01",
            "diagnosis": "Cataract",
            "total_billed": Decimal("30000"),
        },
        line_items=[item("Cataract surgery", "30000")],
        page_texts=["Cataract surgery on left eye"],
    )

    assert result["claim_type"] == "daycare"
    assert result["decision"] == "query"
    assert any("specific waiting period" in reason for reason in result["review_reasons"])


def test_non_network_senior_copay_stacks_then_caps_at_thirty_percent() -> None:
    context = PolicyContext(plan="SENIOR", age=72, date_of_birth="1954-01-01")
    result = adjudicate_claim(
        policy_context=context,
        fields={
            "admission_date": "2027-01-01",
            "discharge_date": "2027-01-03",
            "diagnosis": "Pneumonia",
            "total_billed": Decimal("50000"),
        },
        line_items=[item("Medicines", "50000")],
        page_texts=["Hospital bill"],
        network=False,
    )

    assert result["payable_amount"] == Decimal("35000.00")
    assert "30% total co-payment" in result["line_items"][0]["reason"]
    assert "capped at 30%" in result["decision_reason"]


def test_non_network_copay_is_not_applied_before_2027_cutoff() -> None:
    result = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={
            "admission_date": "2026-12-31",
            "discharge_date": "2027-01-02",
            "diagnosis": "Pneumonia",
            "total_billed": Decimal("50000"),
        },
        line_items=[item("Medicines", "50000")],
        page_texts=["Hospital bill"],
        network=False,
    )

    assert result["decision"] == "approve"
    assert result["payable_amount"] == Decimal("50000.00")
    assert not result["review_reasons"]


def test_new_policy_year_unknown_network_requires_review() -> None:
    result = adjudicate_claim(
        policy_context=PolicyContext(),
        fields={
            "admission_date": "2027-01-01",
            "discharge_date": "2027-01-02",
            "diagnosis": "Pneumonia",
            "total_billed": Decimal("1000"),
        },
        line_items=[item("Medicines", "1000")],
        page_texts=["Hospital bill"],
    )

    assert result["decision"] == "query"
    assert any("network status is unknown" in reason for reason in result["review_reasons"])


def test_daycare_and_non_network_copay_apply_together() -> None:
    result = adjudicate_claim(
        policy_context=PolicyContext(plan="SENIOR", age=72, date_of_birth="1954-01-01"),
        fields={
            "admission_date": "2027-01-01",
            "discharge_date": "2027-01-01",
            "diagnosis": "Chemotherapy",
            "total_billed": Decimal("50000"),
        },
        line_items=[item("Chemotherapy medicines", "50000")],
        page_texts=["Day care chemotherapy"],
        network=False,
    )

    assert result["claim_type"] == "daycare"
    assert result["payable_amount"] == Decimal("35000.00")
    assert result["decision"] == "partial"