from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.extraction import extract_from_paths


PACK = ROOT / "1797832538736-starr_claims_v1"
CLAIMS = PACK / "claims"
DEFAULT_JSON = ROOT / "evals" / "gold_set_predictions.json"
DEFAULT_MARKDOWN = ROOT / "evals" / "gold_set_predictions.md"
FIELD_NAMES = (
    "patient_name",
    "admission_date",
    "discharge_date",
    "diagnosis",
    "total_billed",
)


def normalize_field(field: str, value: Any) -> str:
    if value is None:
        return ""
    if field == "total_billed":
        try:
            return str(Decimal(str(value)).quantize(Decimal("0.01")))
        except InvalidOperation:
            return str(value).strip()
    return " ".join(str(value).strip().lower().replace("_", " ").split())


def field_metrics(gold_rows: list[dict], predictions: dict[str, dict]) -> dict[str, dict]:
    metrics: dict[str, dict] = {}
    for field in FIELD_NAMES:
        tp = fp = fn = support = 0
        for gold in gold_rows:
            gold_value = gold.get(field)
            predicted = predictions.get(gold["claim_id"], {}).get("fields", {}).get(field)
            gold_present = normalize_field(field, gold_value) != ""
            predicted_present = normalize_field(field, predicted) != ""
            if gold_present:
                support += 1
            matches = normalize_field(field, gold_value) == normalize_field(field, predicted)
            if gold_present and predicted_present and matches:
                tp += 1
            else:
                if predicted_present:
                    fp += 1
                if gold_present:
                    fn += 1
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        metrics[field] = {
            "support": support,
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    return metrics


def compare_claim(gold: dict, predicted: dict | None, error: str | None = None) -> dict:
    predicted = predicted or {}
    predicted_fields = predicted.get("fields", {})
    field_comparison = {}
    for field in FIELD_NAMES:
        expected = gold.get(field)
        actual = predicted_fields.get(field)
        field_comparison[field] = {
            "gold": expected,
            "predicted": actual,
            "match": normalize_field(field, expected) == normalize_field(field, actual),
        }

    expected_amount = Decimal(str(gold["payable_amount"]))
    actual_amount_raw = predicted.get("payable_amount")
    actual_amount = Decimal(str(actual_amount_raw)) if actual_amount_raw is not None else None
    expected_decision = gold.get("decision")
    actual_decision = predicted.get("decision")
    return {
        "claim_id": gold["claim_id"],
        "error": error,
        "decision": {
            "gold": expected_decision,
            "predicted": actual_decision,
            "match": expected_decision == actual_decision,
        },
        "payable_amount": {
            "gold": float(expected_amount),
            "predicted": float(actual_amount) if actual_amount is not None else None,
            "absolute_error": float(abs(expected_amount - actual_amount)) if actual_amount is not None else None,
        },
        "fields": field_comparison,
    }


def evaluate(gold_rows: list[dict], predictions: dict[str, dict], errors: dict[str, str] | None = None) -> dict:
    errors = errors or {}
    per_claim = [
        compare_claim(row, predictions.get(row["claim_id"]), errors.get(row["claim_id"]))
        for row in gold_rows
    ]
    count = len(gold_rows)
    amount_errors = [row["payable_amount"]["absolute_error"] for row in per_claim
                     if row["payable_amount"]["absolute_error"] is not None]
    decision_correct = sum(row["decision"]["match"] for row in per_claim)
    unresolved_gold_conflicts = []
    for row in gold_rows:
        try:
            if row.get("decision") == "approve" and Decimal(str(row["payable_amount"])) < Decimal(str(row["total_billed"])):
                unresolved_gold_conflicts.append(row["claim_id"])
        except (InvalidOperation, TypeError):
            continue

    return {
        "summary": {
            "gold_claim_count": count,
            "prediction_count": len(predictions),
            "prediction_coverage": round(len(predictions) / count, 4) if count else None,
            "processing_error_count": len(errors),
            "decision_accuracy": round(decision_correct / count, 4) if count else None,
            "decision_correct": decision_correct,
            "payable_mae": round(sum(amount_errors) / len(amount_errors), 2) if amount_errors else None,
            "payable_mae_claim_count": len(amount_errors),
            "payable_prediction_coverage": round(len(amount_errors) / count, 4) if count else None,
            "field_metrics": field_metrics(gold_rows, predictions),
            "unresolved_gold_decision_conflicts": unresolved_gold_conflicts,
        },
        "per_claim": per_claim,
        "metric_notes": {
            "evaluation_scope": "This evaluator invokes extract_from_paths directly; it does not fetch SOAP policy context or run backend.app.adjudication.adjudicate_claim.",
            "field_f1": "Normalized exact-match micro precision/recall/F1 per field; mismatches count as one false positive and one false negative.",
            "payable_mae": "Mean absolute error in claim currency units over claims with a numeric prediction.",
            "gold_conflicts": "Flagged only; gold labels are not silently changed. The evaluator brief defines approve as full payment, but CLM001 has a gold payable below its billed total.",
        },
    }


def run_evaluation(limit: int | None = None) -> dict:
    index = json.loads((PACK / "claims_index.json").read_text(encoding="utf-8"))
    gold_rows = json.loads((PACK / "gold_set_20.json").read_text(encoding="utf-8"))
    by_id = {item["claim_id"]: item for item in index}
    selected = gold_rows[:limit] if limit else gold_rows
    predictions: dict[str, dict] = {}
    errors: dict[str, str] = {}

    for index_number, gold in enumerate(selected, start=1):
        claim_id = gold["claim_id"]
        print(f"[{index_number}/{len(selected)}] Evaluating {claim_id}", flush=True)
        indexed = by_id.get(claim_id)
        if indexed is None:
            errors[claim_id] = "No claims_index.json entry"
            continue
        paths = sorted(CLAIMS / claim_id / filename for filename in indexed.get("files", []))
        missing = [path.name for path in paths if not path.is_file()]
        if missing:
            errors[claim_id] = f"Missing files: {', '.join(missing)}"
            continue
        try:
            result = extract_from_paths(paths)
            predictions[claim_id] = {
                "decision": result.get("decision"),
                "payable_amount": result.get("payable_amount"),
                "fields": result.get("fields", {}),
                "fraud_flags": result.get("fraud_flags", []),
            }
        except Exception as exc:
            errors[claim_id] = f"{type(exc).__name__}: {exc}"

    return evaluate(selected, predictions, errors)


def write_reports(report: dict, json_path: Path, markdown_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    summary = report["summary"]
    lines = [
        "# Gold-Set Prediction Evaluation",
        "",
        "This is a measured extraction-only baseline. The script calls `extract_from_paths` directly and does not use SOAP policy context or validate policy adjudication.",
        "",
        "## Summary",
        "",
        f"- Gold claims: {summary['gold_claim_count']}",
        f"- Predictions: {summary['prediction_count']}",
        f"- Prediction coverage: {summary['prediction_coverage']}",
        f"- Processing errors: {summary['processing_error_count']}",
        f"- Decision accuracy: {summary['decision_accuracy']}",
        f"- Payable MAE: ₹{summary['payable_mae']} (numeric predictions: {summary['payable_mae_claim_count']}/{summary['gold_claim_count']}; coverage: {summary['payable_prediction_coverage']})",
        f"- Unresolved gold decision conflicts (flagged, not changed): {summary['unresolved_gold_decision_conflicts']}",
        "",
        "## Field Metrics",
        "",
        "| Field | Support | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|",
    ]
    for field, metrics in summary["field_metrics"].items():
        lines.append(
            f"| {field} | {metrics['support']} | {metrics['precision']:.4f} | "
            f"{metrics['recall']:.4f} | {metrics['f1']:.4f} |"
        )
    lines.extend(["", "## Per-Claim Differences", "", "| Claim | Decision | Gold payable | Predicted payable | Abs. error | Field mismatches |", "|---|---|---:|---:|---:|---|"])
    for row in report["per_claim"]:
        payable = row["payable_amount"]
        mismatches = [name for name, result in row["fields"].items() if not result["match"]]
        lines.append(
            f"| {row['claim_id']} | {row['decision']['predicted']} (gold: {row['decision']['gold']}) | "
            f"{payable['gold']:.2f} | {payable['predicted']} | {payable['absolute_error']} | "
            f"{', '.join(mismatches) or '—'} |"
        )
        if row.get("error"):
            lines.append(f"| ↳ Error | {row['error']} | — | — | — | — |")
    lines.extend(["", "## Metric Notes", "", *[f"- {value}" for value in report["metric_notes"].values()], ""])
    markdown_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run extraction-only predictions against the 20-claim gold set; SOAP policy context is not used.")
    parser.add_argument("--limit", type=int, help="Evaluate only the first N gold claims (smoke testing).")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--markdown-out", type=Path)
    args = parser.parse_args()

    report = run_evaluation(args.limit)
    suffix = f"_sample_{args.limit}" if args.limit is not None else ""
    json_path = args.json_out or DEFAULT_JSON.with_name(f"{DEFAULT_JSON.stem}{suffix}{DEFAULT_JSON.suffix}")
    markdown_path = args.markdown_out or DEFAULT_MARKDOWN.with_name(
        f"{DEFAULT_MARKDOWN.stem}{suffix}{DEFAULT_MARKDOWN.suffix}"
    )
    write_reports(report, json_path, markdown_path)
    print(json.dumps(report["summary"], indent=2, default=str))


if __name__ == "__main__":
    main()
