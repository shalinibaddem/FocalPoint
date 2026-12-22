from decimal import Decimal

from scripts.evaluate_gold_set import evaluate, field_metrics, normalize_field


def test_field_metrics_count_exact_match_and_mismatch() -> None:
    gold = [
        {"claim_id": "A", "patient_name": "Geeta Menon", "total_billed": 100},
        {"claim_id": "B", "patient_name": "Dinesh Naidu", "total_billed": 200},
    ]
    predictions = {
        "A": {"fields": {"patient_name": "geeta   menon", "total_billed": Decimal("100.00")}},
        "B": {"fields": {"patient_name": "Wrong Name", "total_billed": None}},
    }

    metrics = field_metrics(gold, predictions)

    assert metrics["patient_name"] == {
        "support": 2,
        "true_positive": 1,
        "false_positive": 1,
        "false_negative": 1,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
    }
    assert metrics["total_billed"]["f1"] == 0.6667


def test_evaluation_reports_claim_diffs_and_flags_gold_conflict() -> None:
    gold = [{
        "claim_id": "CLM001",
        "decision": "approve",
        "payable_amount": 90,
        "total_billed": 100,
        "patient_name": "Example Member",
        "admission_date": None,
        "discharge_date": None,
        "diagnosis": None,
    }]
    predictions = {
        "CLM001": {
            "decision": "partial",
            "payable_amount": Decimal("80"),
            "fields": {"patient_name": "Example Member"},
        }
    }

    report = evaluate(gold, predictions)

    assert report["summary"]["decision_accuracy"] == 0.0
    assert report["summary"]["prediction_coverage"] == 1.0
    assert report["summary"]["payable_mae"] == 10.0
    assert report["summary"]["payable_prediction_coverage"] == 1.0
    assert report["summary"]["unresolved_gold_decision_conflicts"] == ["CLM001"]
    assert report["per_claim"][0]["payable_amount"]["absolute_error"] == 10.0
    assert report["per_claim"][0]["fields"]["patient_name"]["match"]


def test_missing_prediction_is_visible_in_coverage_and_metrics() -> None:
    gold = [{
        "claim_id": "CLM_MISSING",
        "decision": "approve",
        "payable_amount": 90,
        "total_billed": 100,
        "patient_name": "Example Member",
        "admission_date": None,
        "discharge_date": None,
        "diagnosis": None,
    }]

    report = evaluate(gold, {}, {"CLM_MISSING": "OCR failed"})

    assert report["summary"]["prediction_coverage"] == 0.0
    assert report["summary"]["decision_accuracy"] == 0.0
    assert report["summary"]["payable_mae"] is None
    assert report["summary"]["payable_prediction_coverage"] == 0.0
    assert report["summary"]["field_metrics"]["patient_name"]["false_negative"] == 1


def test_field_normalization_is_stable() -> None:
    assert normalize_field("patient_name", "  Geeta  Menon ") == "geeta menon"
    assert normalize_field("total_billed", "100") == "100.00"
