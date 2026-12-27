from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from backend.app.adjudication import adjudicate_claim

CASE_PATH = ROOT / "evals" / "m7_rule_cases.json"
JSON_OUT = ROOT / "evals" / "m7_rule_evaluation.json"
MARKDOWN_OUT = ROOT / "evals" / "m7_rule_evaluation.md"
EXPECTED_AFTER = {
    "M7-01": Decimal("35000.00"),
    "M7-02": Decimal("30000.00"),
    "M7-03": Decimal("42500.00"),
    "M7-04": Decimal("35000.00"),
    "M7-05": Decimal("21000.00"),
}
EXPECTED_CLAIM_TYPES = {
    "M7-01": "daycare",
    "M7-02": "daycare",
    "M7-03": "inpatient",
    "M7-04": "inpatient",
    "M7-05": "daycare",
}
EXPECTED_DECISIONS = {
    "M7-01": "partial",
    "M7-02": "approve",
    "M7-03": "partial",
    "M7-04": "partial",
    "M7-05": "partial",
}


def _run_case(case: dict[str, Any], revised: bool) -> dict[str, Any]:
    fields = {
        "admission_date": case["admission_date"],
        "discharge_date": case["discharge_date"],
        "diagnosis": case["diagnosis"],
        "total_billed": Decimal(case["total_billed"]),
    }
    if not revised:
        fields["admission_date"] = date.fromisoformat(fields["admission_date"]).replace(year=2026).isoformat()
        fields["discharge_date"] = date.fromisoformat(fields["discharge_date"]).replace(year=2026).isoformat()
    context = SimpleNamespace(
        plan=case["plan"],
        age=case["age"],
        date_of_birth=case["date_of_birth"],
        sum_insured=Decimal("500000"),
        first_policy_start_date="2020-01-01",
    )
    line_items = [
        {"description": description, "amount": Decimal(amount), "source": {"source_file": "synthetic.pdf", "page": 1}}
        for description, amount in case["line_items"]
    ]
    return adjudicate_claim(
        policy_context=context,
        fields=fields,
        line_items=line_items,
        page_texts=case["page_texts"],
        discharge_summary_texts=case["discharge_summary_texts"],
        network=case["network"] if revised else None,
    )


def run_evaluation() -> dict[str, Any]:
    cases = json.loads(CASE_PATH.read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        before = _run_case(case, revised=False)
        after = _run_case(case, revised=True)
        expected = EXPECTED_AFTER[case["case_id"]]
        expected_claim_type = EXPECTED_CLAIM_TYPES[case["case_id"]]
        expected_decision = EXPECTED_DECISIONS[case["case_id"]]
        rows.append({
            "case_id": case["case_id"],
            "scenario": case["scenario"],
            "before": {
                "claim_type": before["claim_type"],
                "payable_amount": str(before["payable_amount"]),
                "decision": before["decision"],
            },
            "after": {
                "claim_type": after["claim_type"],
                "payable_amount": str(after["payable_amount"]),
                "decision": after["decision"],
            },
            "expected_after_payable": str(expected),
            "after_payable_match": after["payable_amount"] == expected,
            "expected_after_claim_type": expected_claim_type,
            "after_claim_type_match": after["claim_type"] == expected_claim_type,
            "expected_after_decision": expected_decision,
            "after_decision_match": after["decision"] == expected_decision,
            "after_expected_rule_match": (
                after["payable_amount"] == expected
                and after["claim_type"] == expected_claim_type
                and after["decision"] == expected_decision
            ),
        })
    before_sum = sum((Decimal(row["before"]["payable_amount"]) for row in rows), Decimal("0"))
    after_sum = sum((Decimal(row["after"]["payable_amount"]) for row in rows), Decimal("0"))
    matches = sum(row["after_payable_match"] for row in rows)
    rule_matches = sum(row["after_expected_rule_match"] for row in rows)
    return {
        "summary": {
            "case_count": len(rows),
            "before_payable_total": str(before_sum.quantize(Decimal("0.01"))),
            "after_payable_total": str(after_sum.quantize(Decimal("0.01"))),
            "before_payable_mean": str((before_sum / len(rows)).quantize(Decimal("0.01"))),
            "after_payable_mean": str((after_sum / len(rows)).quantize(Decimal("0.01"))),
            "after_expected_payable_matches": matches,
            "after_expected_payable_accuracy": f"{matches}/{len(rows)}" if rows else "0/0",
            "after_expected_rule_matches": rule_matches,
            "after_expected_rule_accuracy": f"{rule_matches}/{len(rows)}" if rows else "0/0",
            "claim_type_counts_before": {
                key: sum(row["before"]["claim_type"] == key for row in rows)
                for key in ("inpatient", "daycare")
            },
            "claim_type_counts_after": {
                key: sum(row["after"]["claim_type"] == key for row in rows)
                for key in ("inpatient", "daycare")
            },
        },
        "evaluation_scope": (
            "Five synthetic, authored rule-evaluation cases. Before runs the same policy adjudicator with admission dates "
            "shifted to 2026 and the network adjustment disabled; after runs with 2027 dates and supplied network status. "
            "This is a deterministic rules regression set, not the extraction-only 20-claim gold-set metric."
        ),
        "cases": rows,
    }


def write_reports(report: dict[str, Any], json_path: Path, markdown_path: Path) -> None:
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = report["summary"]
    lines = [
        "# M7 Rules Evaluation",
        "",
        report["evaluation_scope"],
        "",
        "## Summary",
        "",
        f"- Authored cases: {summary['case_count']}",
        f"- Expected payable matches after change: {summary['after_expected_payable_accuracy']}",
        f"- Expected type/decision/payable rule matches after change: {summary['after_expected_rule_accuracy']}",
        f"- Before payable total / mean: ₹{summary['before_payable_total']} / ₹{summary['before_payable_mean']}",
        f"- After payable total / mean: ₹{summary['after_payable_total']} / ₹{summary['after_payable_mean']}",
        f"- Claim types before: {summary['claim_type_counts_before']}",
        f"- Claim types after: {summary['claim_type_counts_after']}",
        "",
        "## Case results",
        "",
        "| Case | Scenario | Before type / payable | After type / payable | Expected type / decision / payable | Match |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in report["cases"]:
        lines.append(
            f"| {row['case_id']} | {row['scenario']} | {row['before']['claim_type']} / ₹{row['before']['payable_amount']} "
            f"| {row['after']['claim_type']} / ₹{row['after']['payable_amount']} "
            f"| {row['expected_after_claim_type']} / {row['expected_after_decision']} / ₹{row['expected_after_payable']} "
            f"| {'yes' if row['after_expected_rule_match'] else 'NO'} |"
        )
    lines.append("")
    markdown_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare synthetic Starr M7 rule cases before and after the 2027 effective date.")
    parser.add_argument("--json-out", type=Path, default=JSON_OUT)
    parser.add_argument("--markdown-out", type=Path, default=MARKDOWN_OUT)
    args = parser.parse_args()
    report = run_evaluation()
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
    write_reports(report, args.json_out, args.markdown_out)
    print(json.dumps(report["summary"], indent=2))
    if report["summary"]["after_expected_rule_matches"] != report["summary"]["case_count"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
