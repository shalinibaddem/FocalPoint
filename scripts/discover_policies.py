from __future__ import annotations

import json
import re
from pathlib import Path

import fitz


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "1797832538736-starr_claims_v1"
POLICIES = PACK / "policies"
OUT = ROOT / "evals"

POLICY_FILES = {
    "STH_SMART_HEALTH": "smart_policy_wording.pdf",
    "STH_FAMILY_FLOATER": "family_policy_wording.pdf",
    "STH_SENIOR_CARE": "senior_policy_wording.pdf",
}

CLAUSE_PATTERN = re.compile(
    r"(?<!\d)(\d(?:\.\d)+)\s+([A-Z][^\n]*?|[^\n]*?)(?=\s+\d(?:\.\d)+\s|$)",
    re.DOTALL,
)


def find_clause_pages(pdf_path: Path, clause_ids: list[str]) -> dict[str, list[int]]:
    locations: dict[str, list[int]] = {clause_id: [] for clause_id in clause_ids}
    with fitz.open(pdf_path) as doc:
        for page_number in range(1, len(doc) + 1):
            text = doc.load_page(page_number - 1).get_text("text")
            normalized = " ".join(text.split())
            for clause_id in clause_ids:
                if clause_id in normalized:
                    locations[clause_id].append(page_number)
    return locations


def extract_policy_text(pdf_path: Path) -> tuple[list[dict], list[dict]]:
    pages = []
    clause_text = []

    with fitz.open(pdf_path) as doc:
        full_text_parts = []
        for page_number in range(1, len(doc) + 1):
            text = doc.load_page(page_number - 1).get_text("text")
            normalized = " ".join(text.split())
            pages.append({"page": page_number, "text": normalized})
            full_text_parts.append(normalized)

        full_text = " ".join(full_text_parts)

        # Each policy uses stable numbered clause IDs. Extract each clause until the next ID.
        matches = list(re.finditer(r"(?<!\d)(\d+\.\d+)\s+", full_text))
        for index, match in enumerate(matches):
            clause_id = match.group(1)
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(full_text)
            excerpt = " ".join(full_text[start:end].split())
            excerpt = re.sub(r"\s+(?:[2-7]\.\s+(?:Coverage|Waiting periods|Limits|Exclusions|Cost sharing|Claims)).*$", "", excerpt)

            page_numbers = []
            for page in pages:
                if re.search(rf"(?<!\d){re.escape(clause_id)}\s", page["text"]):
                    page_numbers.append(page["page"])

            clause_text.append({
                "clause_id": clause_id,
                "excerpt": excerpt,
                "pages": page_numbers,
            })

    return pages, clause_text


def rules_for(policy_id: str) -> dict:
    common = {
        "initial_waiting_period_days": 30,
        "specific_waiting_period_months": 24,
        "specific_waiting_categories": [
            "cataract", "inguinal hernia", "knee replacement", "hysterectomy", "kidney stones"
        ],
        "non_payable_items": [
            "admission kit", "toiletries", "attendant charges", "documentation charges",
            "gloves", "diet charges for attendant", "telephone charges", "cosmetic charges"
        ],
        "deduction_order": [
            "waiting_period_and_exclusions",
            "non_payable_items",
            "room_rent_and_proportionate_deduction",
            "cataract_sub_limit",
            "co_pay",
        ],
    }

    if policy_id == "STH_SMART_HEALTH":
        return {
            **common,
            "room_rent_normal_limit": "1% of sum insured per day",
            "room_rent_icu_limit": "2% of sum insured per day",
            "cataract_sub_limit_per_eye": 40000,
            "co_pay": {"percentage": 10, "applies_when": "insured age 61 or above at admission"},
        }
    if policy_id == "STH_FAMILY_FLOATER":
        return {
            **common,
            "room_rent_normal_limit": 6000,
            "room_rent_normal_limit_unit": "INR per day",
            "room_rent_icu_limit": 12000,
            "room_rent_icu_limit_unit": "INR per day",
            "cataract_sub_limit_per_eye": 35000,
            "co_pay": {"percentage": 0, "applies_when": "never"},
        }
    if policy_id == "STH_SENIOR_CARE":
        return {
            **common,
            "room_rent_normal_limit": 5000,
            "room_rent_normal_limit_unit": "INR per day",
            "room_rent_icu_limit": 10000,
            "room_rent_icu_limit_unit": "INR per day",
            "cataract_sub_limit_per_eye": 30000,
            "co_pay": {"percentage": 20, "applies_when": "every admissible claim"},
        }
    raise KeyError(policy_id)


def main() -> None:
    policy_records = []

    for policy_id, filename in POLICY_FILES.items():
        pdf_path = POLICIES / filename
        pages, clauses = extract_policy_text(pdf_path)
        policy_records.append({
            "policy_id": policy_id,
            "source_file": filename,
            "page_count": len(pages),
            "rules": rules_for(policy_id),
            "clauses": clauses,
        })

    report = {
        "source": "Supplied Starr policy PDFs",
        "versioning_rule": "The policy wording and extracted rule configuration must be reviewed and versioned together.",
        "policies": policy_records,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "policy_discovery.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Policy Discovery",
        "",
        "The following rules are transcribed from the three supplied policy wordings.",
        "",
    ]

    for policy in policy_records:
        lines.extend([
            f"## {policy['policy_id']}",
            "",
            f"Source: `{policy['source_file']}` ({policy['page_count']} pages)",
            "",
            "### Machine-readable rules",
            "",
            "```json",
            json.dumps(policy["rules"], indent=2),
            "```",
            "",
            "### Clauses",
            "",
        ])
        for clause in policy["clauses"]:
            pages = ", ".join(str(page) for page in clause["pages"])
            excerpt = clause["excerpt"][:500]
            lines.append(f"- **Clause {clause['clause_id']}**, page(s): {pages or 'not extracted'} — {excerpt}")
        lines.append("")

    (OUT / "policy_discovery.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({
        "policies_discovered": len(policy_records),
        "clauses_by_policy": {p["policy_id"]: len(p["clauses"]) for p in policy_records},
    }, indent=2))


if __name__ == "__main__":
    main()
