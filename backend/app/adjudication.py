from __future__ import annotations

import json
import re
from calendar import monthrange
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any


CENT = Decimal("0.01")
RULES_EFFECTIVE_DATE = date(2027, 1, 1)
RULES_VERSION = "starr-2027-01-01"
LEGACY_RULES_VERSION = "starr-pre-2027"
ROOT = Path(__file__).resolve().parents[2]
POLICY_DISCOVERY_PATH = ROOT / "evals" / "policy_discovery.json"


def _load_policy_discovery() -> dict[str, dict[str, Any]]:
    raw = json.loads(POLICY_DISCOVERY_PATH.read_text(encoding="utf-8"))
    return {entry["policy_id"]: entry for entry in raw["policies"]}


POLICIES = _load_policy_discovery()
PLAN_POLICY_IDS = {
    "SMART": "STH_SMART_HEALTH",
    "SMART HEALTH": "STH_SMART_HEALTH",
    "STH_SMART_HEALTH": "STH_SMART_HEALTH",
    "FAMILY": "STH_FAMILY_FLOATER",
    "FAMILY FLOATER": "STH_FAMILY_FLOATER",
    "STH_FAMILY_FLOATER": "STH_FAMILY_FLOATER",
    "SENIOR": "STH_SENIOR_CARE",
    "SENIOR CARE": "STH_SENIOR_CARE",
    "STH_SENIOR_CARE": "STH_SENIOR_CARE",
}

NON_PAYABLE_ALIASES = {
    "admission kit": ("admission kit", "admission pack"),
    "toiletries": ("toiletries", "toiletry"),
    "attendant charges": ("attendant charges", "attendant fee", "attendant fees"),
    "documentation charges": ("documentation charges", "document charges"),
    "gloves": ("gloves",),
    "diet charges for attendant": ("diet charges for attendant", "attendant diet"),
    "telephone charges": ("telephone charges", "telephone", "phone charges"),
    "cosmetic charges": ("cosmetic charges",),
}


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _clause(policy: dict[str, Any], clause_id: str) -> dict[str, Any]:
    for clause in policy["clauses"]:
        if clause["clause_id"] == clause_id:
            return {
                "policy_id": policy["policy_id"],
                "clause_id": clause_id,
                "page": clause["pages"][0],
                "excerpt": clause["excerpt"],
            }
    raise ValueError(f"Policy clause {clause_id} missing from {policy['policy_id']}")


def _iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return None


def classify_claim_type(fields: dict[str, Any], discharge_summary_texts: list[str] | None = None) -> str:
    admission = _iso_date(fields.get("admission_date"))
    discharge = _iso_date(fields.get("discharge_date"))
    if admission is None or admission < RULES_EFFECTIVE_DATE:
        return "inpatient"
    text = "\n".join(discharge_summary_texts or []).lower()
    return "daycare" if re.search(r"\bday[- ]care\b", text) or (discharge is not None and admission == discharge) else "inpatient"


def _add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return date(year, month, day)


def _age_on(birth_date: date, on_date: date) -> int:
    return on_date.year - birth_date.year - ((on_date.month, on_date.day) < (birth_date.month, birth_date.day))


def _category(description: str) -> str:
    text = description.lower()
    if re.search(r"\b(room|accommodation)\b", text):
        return "room"
    if "nurs" in text:
        return "nursing"
    if re.search(r"\b(doctor|physician|consultation|visit)\b", text):
        return "doctor"
    if re.search(r"\b(surgeon|surgery|surgical)\b", text):
        return "surgeon"
    if "anaesthet" in text or "anesthet" in text:
        return "anaesthetist"
    if re.search(r"\b(ot|operation theatre|operating theatre)\b", text):
        return "ot"
    if re.search(r"\b(pharmacy|medicine|medicines|drug)\b", text):
        return "pharmacy"
    if re.search(r"\b(implant|consumable|diagnostic|test|lab)\b", text):
        return "unreduced"
    return "other"


def _non_payable(description: str, configured_items: list[str]) -> str | None:
    normalized = re.sub(r"[^a-z0-9 ]", " ", description.lower())
    normalized = " ".join(normalized.split())
    for item in configured_items:
        for alias in NON_PAYABLE_ALIASES.get(item, (item,)):
            if re.search(rf"\b{re.escape(alias)}\b", normalized):
                return item
    return None


def _specific_waiting_category(diagnosis: str | None, categories: list[str]) -> str | None:
    normalized = (diagnosis or "").lower()
    return next((item for item in categories if item in normalized), None)


def adjudicate_claim(
    *,
    policy_context: Any,
    fields: dict[str, Any],
    line_items: list[dict[str, Any]],
    page_texts: list[str],
    network: bool | None = None,
    discharge_summary_texts: list[str] | None = None,
) -> dict[str, Any]:
    """Apply discovered policy rules with explicit citations and conservative review gates."""
    plan_name = str(getattr(policy_context, "plan", ""))
    policy_id = PLAN_POLICY_IDS.get(plan_name.strip().upper())
    if policy_id is None:
        return {
            "status": "query",
            "decision": "query",
            "payable_amount": Decimal("0.00"),
            "policy_id": None,
            "review_reasons": [f"Unsupported policy plan returned by core: {plan_name or 'missing'}"],
            "line_items": [],
        }

    policy = POLICIES[policy_id]
    rules = policy["rules"]
    review_reasons: list[str] = []
    admission = _iso_date(fields.get("admission_date"))
    discharge = _iso_date(fields.get("discharge_date"))
    new_policy_year = admission is not None and admission >= RULES_EFFECTIVE_DATE
    rule_version = RULES_VERSION if new_policy_year else LEGACY_RULES_VERSION
    claim_type = classify_claim_type(fields, discharge_summary_texts)
    start_date = _iso_date(getattr(policy_context, "first_policy_start_date", None))
    diagnosis = fields.get("diagnosis")
    full_text = "\n".join(page_texts).lower()
    is_accident = bool(re.search(r"\b(accident|road traffic accident|rta|trauma due to fall)\b", full_text))
    is_cosmetic = bool(re.search(r"\b(cosmetic treatment|cosmetic surgery|beautification)\b", full_text))
    is_self_inflicted = bool(re.search(r"\b(self[- ]inflicted|self harm|self-harm)\b", full_text))
    outside_india = bool(re.search(r"\b(outside india|foreign hospital|overseas treatment)\b", full_text))

    if not admission:
        review_reasons.append("Admission date is required to verify waiting-period eligibility")
    if not start_date:
        review_reasons.append("Core policy start date is unavailable for waiting-period checks")
    if is_cosmetic or is_self_inflicted or outside_india:
        exclusion = "cosmetic treatment" if is_cosmetic else "self-inflicted injury" if is_self_inflicted else "treatment outside India"
        review_reasons.append(f"Potential clause 5.2 exclusion requires officer verification: {exclusion}")

    specific_category = _specific_waiting_category(diagnosis, rules["specific_waiting_categories"])
    if specific_category and admission and start_date:
        if admission < _add_months(start_date, int(rules["specific_waiting_period_months"])):
            review_reasons.append(
                f"{specific_category} treatment falls within the specific waiting period; verify continuous coverage and exceptions"
            )
    elif specific_category and (not admission or not start_date):
        review_reasons.append(f"Cannot verify the specific waiting period for {specific_category}")

    if admission and start_date and not is_accident:
        day_delta = (admission - start_date).days
        if 0 <= day_delta < int(rules["initial_waiting_period_days"]):
            review_reasons.append("Admission is within the initial waiting period; illness onset must be verified")

    if not line_items:
        review_reasons.append("No bill line items were confidently extracted")
    if admission and discharge and discharge < admission:
        review_reasons.append("Discharge date precedes admission date")

    lines: list[dict[str, Any]] = []
    for source in line_items:
        billed = Decimal(str(source["amount"]))
        lines.append({
            "description": source["description"],
            "billed_amount": _money(billed),
            "allowed_amount": _money(billed),
            "deduction_amount": Decimal("0.00"),
            "payable_amount": _money(billed),
            "reason": "Eligible under the discovered in-patient treatment wording; no applicable deduction identified.",
            "adjustments": [],
            "policy_citation": _clause(policy, "2.1"),
            "policy_citations": [_clause(policy, "2.1")],
            "source": source.get("source"),
        })

    def apply_line(index: int, allowed: Decimal, reason: str, clause_id: str) -> None:
        allowed = min(lines[index]["allowed_amount"], max(Decimal("0"), _money(allowed)))
        previous = lines[index]["allowed_amount"]
        lines[index]["allowed_amount"] = allowed
        deduction = _money(previous - allowed)
        lines[index]["deduction_amount"] = _money(lines[index]["deduction_amount"] + deduction)
        if deduction > 0:
            lines[index]["adjustments"].append({
                "amount": deduction,
                "reason": reason,
                "policy_citation": _clause(policy, clause_id),
            })
            lines[index]["reason"] = "; ".join(adjustment["reason"] for adjustment in lines[index]["adjustments"])
        lines[index]["policy_citation"] = _clause(policy, clause_id)
        citation = _clause(policy, clause_id)
        if citation not in lines[index]["policy_citations"]:
            lines[index]["policy_citations"].append(citation)

    # Apply rules in the discovered order: exclusions/waiting -> non-payables -> caps -> co-pay.
    for index, line in enumerate(lines):
        matched_item = _non_payable(line["description"], rules["non_payable_items"])
        if matched_item:
            apply_line(index, Decimal("0"), f"Non-payable item: {matched_item}.", "5.1")

    room_indices = [i for i, line in enumerate(lines) if _category(line["description"]) == "room"]
    room_total = sum((lines[i]["allowed_amount"] for i in room_indices), Decimal("0"))
    room_days = (discharge - admission).days + 1 if admission and discharge and discharge >= admission else None
    if room_total and room_days and claim_type != "daycare":
        room_text = " ".join(page_texts).lower()
        is_icu = bool(re.search(r"\b(icu|intensive care)\b", room_text))
        room_limit_raw = rules["room_rent_icu_limit"] if is_icu else rules["room_rent_normal_limit"]
        if isinstance(room_limit_raw, str):
            sum_insured = Decimal(str(getattr(policy_context, "sum_insured", "0")))
            if sum_insured <= 0:
                review_reasons.append("A valid sum insured is required to calculate the room-rent limit")
                sum_insured = Decimal("0")
            rate = Decimal("0.02") if is_icu else Decimal("0.01")
            room_daily_limit = sum_insured * rate
        else:
            room_daily_limit = Decimal(str(room_limit_raw))
        room_cap = _money(room_daily_limit * room_days)
        if room_total > room_cap:
            room_ratio = room_cap / room_total if room_total else Decimal("1")
            for index in room_indices:
                apply_line(index, lines[index]["allowed_amount"] * room_ratio, "Room rent limited to the policy daily cap.", "4.1")
            proportional_categories = {"nursing", "doctor", "surgeon", "anaesthetist", "ot"}
            for index, line in enumerate(lines):
                if _category(line["description"]) in proportional_categories:
                    apply_line(index, line["allowed_amount"] * room_ratio,
                               f"Proportionately reduced by room-cap ratio {room_ratio.quantize(Decimal('0.0001'))}.", "4.2")
    elif room_total and claim_type != "daycare":
        review_reasons.append("Room charges found, but hospitalization dates are insufficient to calculate a per-day room cap")

    if diagnosis and "cataract" in diagnosis.lower():
        cataract_indices = [
            i for i, line in enumerate(lines)
            if re.search(r"cataract|ophthalm|eye surgery", line["description"], re.I)
        ]
        if not cataract_indices:
            review_reasons.append("Cataract diagnosis found but related bill lines could not be isolated for the sub-limit")
        else:
            eye_mentions = re.findall(r"\b(left|right)\s+eye\b|\b(one|two|both)\s+eyes\b", full_text)
            if any("both" in match or "two" in match for match in eye_mentions):
                eye_count = 2
            elif any("left" in match or "right" in match or "one" in match for match in eye_mentions):
                eye_count = 1
            else:
                eye_count = 1
                review_reasons.append("Eye count is not explicit; cataract payable assumes one eye pending officer review")
            cataract_cap = Decimal(str(rules["cataract_sub_limit_per_eye"])) * eye_count
            current_total = sum((lines[i]["allowed_amount"] for i in cataract_indices), Decimal("0"))
            if current_total > cataract_cap:
                ratio = cataract_cap / current_total
                for index in cataract_indices:
                    apply_line(index, lines[index]["allowed_amount"] * ratio,
                               f"Cataract-related charges capped at INR {cataract_cap} for {eye_count} eye(s).", "4.3")

    co_pay = rules["co_pay"]
    birth_date = _iso_date(getattr(policy_context, "date_of_birth", None))
    age = _age_on(birth_date, admission) if birth_date and admission else getattr(policy_context, "age", None)
    percentage = Decimal(str(co_pay["percentage"]))
    applies = percentage > 0 and (
        co_pay["applies_when"] == "every admissible claim"
        or (age is not None and int(age) >= 61)
    )
    if co_pay["percentage"] and co_pay["applies_when"] != "every admissible claim" and age is None:
        review_reasons.append("Member age is unavailable to determine whether the policy co-pay applies")
    age_percentage = percentage if applies else Decimal("0")
    network_percentage = Decimal("0")
    if new_policy_year:
        if network is None:
            review_reasons.append("Hospital network status is unknown; officer confirmation is required")
        elif network is False:
            network_percentage = Decimal("15")
    total_copay_percentage = min(Decimal("30"), age_percentage + network_percentage)
    copay_summary = f"total co-pay {total_copay_percentage}%"
    if network_percentage:
        copay_summary += f" including non-network hospital co-pay (age {age_percentage}% + non-network 15%"
        if age_percentage + network_percentage > Decimal("30"):
            copay_summary += "; capped at 30%"
        copay_summary += ")"
    if total_copay_percentage:
        combined_factor = (Decimal("100") - total_copay_percentage) / Decimal("100")
        if network_percentage:
            copay_reason = (
                f"{total_copay_percentage}% total co-payment applied after other deductions "
                f"(age {age_percentage}% + non-network 15%"
                + ("; capped at 30%" if age_percentage + network_percentage > Decimal("30") else "")
                + ")."
            )
        else:
            copay_reason = f"{age_percentage}% age-based co-payment applied after other deductions."
        for index, line in enumerate(lines):
            if line["allowed_amount"] > 0:
                apply_line(index, line["allowed_amount"] * combined_factor, copay_reason, "6.1")

    payable_amount = sum((line["allowed_amount"] for line in lines), Decimal("0"))
    total_deductions = sum((line["deduction_amount"] for line in lines), Decimal("0"))
    if review_reasons:
        decision = "query"
        status = "review_required"
    else:
        total = Decimal(str(fields.get("total_billed") or payable_amount))
        decision = "reject" if payable_amount <= 0 else "partial" if payable_amount < total else "approve"
        status = "complete"

    for line in lines:
        line["payable_amount"] = _money(line["allowed_amount"])
        line["allowed_amount"] = _money(line["allowed_amount"])
        line["deduction_amount"] = _money(line["deduction_amount"])
        line["billed_amount"] = _money(line["billed_amount"])

    return {
        "status": status,
        "decision": decision,
        "payable_amount": _money(payable_amount),
        "total_deductions": _money(total_deductions),
        "policy_id": policy_id,
        "rule_version": rule_version,
        "claim_type": claim_type,
        "decision_reason": (f"{claim_type.title()} claim; room-rent cap and proportionate deduction {'do not apply' if claim_type == 'daycare' else 'apply under the existing policy rules'}; {copay_summary}" + ("; officer review required: " + "; ".join(review_reasons) if review_reasons else ".")),
        "review_reasons": review_reasons,
        "line_items": lines,
    }
