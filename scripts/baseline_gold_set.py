from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "1797832538736-starr_claims_v1"
CLAIMS = PACK / "claims"
OUT = ROOT / "evals"

ALLOWED_DECISIONS = {"approve", "partial", "reject", "query"}
FIELD_NAMES = (
    "patient_name",
    "admission_date",
    "discharge_date",
    "diagnosis",
    "total_billed",
)


def normalize(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().lower().replace("_", " ").split())


def main() -> None:
    claims_index = json.loads((PACK / "claims_index.json").read_text(encoding="utf-8"))
    gold = json.loads((PACK / "gold_set_20.json").read_text(encoding="utf-8"))

    index_by_claim = {item["claim_id"]: item for item in claims_index}
    gold_ids = [item["claim_id"] for item in gold]

    duplicate_gold_ids = sorted(
        claim_id for claim_id, count in Counter(gold_ids).items() if count > 1
    )

    missing_index = sorted(set(gold_ids) - set(index_by_claim))
    missing_claim_directories = sorted(
        claim_id for claim_id in gold_ids if not (CLAIMS / claim_id).is_dir()
    )

    missing_files = []
    invalid_decisions = []
    invalid_amounts = []
    field_coverage = {field: 0 for field in FIELD_NAMES}

    gold_rows = []
    payable_amounts = []

    for row in gold:
        claim_id = row["claim_id"]
        indexed = index_by_claim.get(claim_id)

        if row.get("decision") not in ALLOWED_DECISIONS:
            invalid_decisions.append(claim_id)

        amount = row.get("payable_amount")
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or amount < 0:
            invalid_amounts.append(claim_id)
        else:
            payable_amounts.append(amount)

        for field in FIELD_NAMES:
            if row.get(field) not in (None, ""):
                field_coverage[field] += 1

        if indexed:
            for filename in indexed["files"]:
                path = CLAIMS / claim_id / filename
                if not path.is_file():
                    missing_files.append(f"{claim_id}/{filename}")

        gold_rows.append({
            "claim_id": claim_id,
            "policy_number": indexed["policy_number"] if indexed else None,
            "decision": row.get("decision"),
            "payable_amount": amount,
            "reason": row.get("reason"),
            "policy_clauses": row.get("policy_clauses", []),
            "patient_name": row.get("patient_name"),
            "admission_date": row.get("admission_date"),
            "discharge_date": row.get("discharge_date"),
            "diagnosis": row.get("diagnosis"),
            "total_billed": row.get("total_billed"),
        })

    distributions = {
        "decision": dict(sorted(Counter(row["decision"] for row in gold_rows).items())),
        "policy_number": dict(sorted(Counter(row["policy_number"] for row in gold_rows).items())),
    }

    summary = {
        "gold_count": len(gold),
        "unique_gold_claim_count": len(set(gold_ids)),
        "duplicate_gold_ids": duplicate_gold_ids,
        "missing_index_entries": missing_index,
        "missing_claim_directories": missing_claim_directories,
        "missing_claim_files": missing_files,
        "invalid_decisions": invalid_decisions,
        "invalid_payable_amounts": invalid_amounts,
        "field_coverage": field_coverage,
        "decision_distribution": distributions["decision"],
        "policy_number_distribution": distributions["policy_number"],
        "payable_amount_min": min(payable_amounts) if payable_amounts else None,
        "payable_amount_max": max(payable_amounts) if payable_amounts else None,
        "payable_amount_mean": round(sum(payable_amounts) / len(payable_amounts), 2) if payable_amounts else None,
        "model_baseline_decision_accuracy": None,
        "model_baseline_payable_mae": None,
        "model_baseline_field_f1": None,
    }

    report = {
        "summary": summary,
        "gold_claims": gold_rows,
        "metric_definitions": {
            "decision_accuracy": "correct_predictions / gold_claim_count",
            "payable_mae": "sum(abs(predicted_payable - gold_payable)) / gold_claim_count",
            "field_f1": "For each field: 2 * precision * recall / (precision + recall)",
        },
        "baseline_status": "Gold-set integrity established; model metrics require the extraction/adjudication pipeline.",
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "gold_set_baseline.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Gold-Set Baseline",
        "",
        "## Integrity Summary",
        "",
    ]
    for key, value in summary.items():
        lines.append(f"- **{key}:** {value}")

    lines.extend([
        "",
        "## Metric Definitions",
        "",
        "- **Decision accuracy:** correct predictions divided by 20 gold claims",
        "- **Payable MAE:** mean absolute difference in rupees",
        "- **Field F1:** normalized exact-match precision and recall by field",
        "",
        "## Baseline Status",
        "",
        "Gold-set integrity is established. Model accuracy, MAE and field F1 will be calculated after extraction and adjudication produce predictions.",
    ])
    (OUT / "gold_set_baseline.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
