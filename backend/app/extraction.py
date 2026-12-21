from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import fitz


_RAPID_OCR = None


def _ocr_engine():
    global _RAPID_OCR
    if _RAPID_OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _RAPID_OCR = RapidOCR()
    return _RAPID_OCR


def _ocr_bytes(content: bytes) -> str:
    result = _ocr_engine()(content)
    if not result or not result[0]:
        return ""
    return " | ".join(str(item[1]) for item in result[0])


def extract_document_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        document = fitz.open(path)
        chunks: list[str] = []
        for page in document:
            native = page.get_text("text").strip()
            if len(native) >= 40:
                chunks.append(native)
            else:
                pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                chunks.append(_ocr_bytes(pixmap.tobytes("png")))
        return "\n".join(chunks)
    return _ocr_bytes(path.read_bytes())


def _money(text: str) -> Decimal | None:
    normalized = text.replace(",", "").replace("Rs", "").replace("INR", "")
    match = re.search(r"\d+(?:\.\d{1,2})?", normalized)
    return Decimal(match.group(0)) if match else None


def extract_claim_fields(document_texts: list[str]) -> dict:
    text = "\n".join(document_texts)

    name_match = re.search(r"(?:Patient|Member|Name):\s*([^|\n]+)", text, re.I)
    patient_name = re.sub(r"\s+", " ", name_match.group(1).strip()) if name_match else None

    admitted_match = re.search(r"(?:Admitted|Date of admission|Admission date)[^0-9]*([0-9]{4}-[0-9]{2}-[0-9]{2})", text, re.I)
    discharged_match = re.search(r"(?:Discharged|Date of discharge|Discharge date)[^0-9]*([0-9]{4}-[0-9]{2}-[0-9]{2})", text, re.I)

    diagnosis_match = re.search(r"Diagnosis:\s*(?:\|\s*)?([^|\n]+)", text, re.I)
    diagnosis = None
    if diagnosis_match:
        diagnosis = re.sub(r"\s*\([A-Z][0-9]+\)\s*$", "", diagnosis_match.group(1).strip())
        diagnosis = diagnosis.replace(".", " ").replace("  ", " ").strip()

    total_billed = None
    total_match = re.search(r"TOTAL\s*(?:\||Amount\(Rs\))?\s*([0-9,]+(?:\.\d{1,2})?)", text, re.I)
    if total_match:
        total_billed = _money(total_match.group(1))

    return {
        "patient_name": patient_name,
        "admission_date": admitted_match.group(1) if admitted_match else None,
        "discharge_date": discharged_match.group(1) if discharged_match else None,
        "diagnosis": diagnosis,
        "total_billed": total_billed,
    }


def extract_from_paths(paths: list[Path]) -> dict:
    texts = [extract_document_text(path) for path in paths]
    fields = extract_claim_fields(texts)

    fraud_flags: list[str] = []
    if fields["admission_date"] and fields["discharge_date"]:
        try:
            if fields["discharge_date"] < fields["admission_date"]:
                fraud_flags.append("impossible_dates")
        except TypeError:
            pass

    # Initial Step 6 rule check: apply only explicitly identifiable 5.1 non-payable items.
    combined = "\n".join(texts).lower()
    deductions = Decimal("0")
    compact = combined.replace(" ", "").replace("-", "")
    if "dietchargesforattendant" in compact:
        match = re.search(r"diet\s*charges\s*for\s*attendant\s*(?:\|)?\s*([0-9,]+(?:\.\d{1,2})?)", combined, re.I)
        if match:
            deductions += _money(match.group(1)) or Decimal("0")
    if "gloves" in compact:
        match = re.search(r"gloves\s*(?:\|)?\s*([0-9,]+(?:\.\d{1,2})?)", combined, re.I)
        if match:
            deductions += _money(match.group(1)) or Decimal("0")

    total = fields["total_billed"]
    payable = max(Decimal("0"), total - deductions) if total is not None else Decimal("0")
    if total is None:
        decision = "query"
    elif payable < total:
        decision = "partial"
    else:
        decision = "approve"

    return {
        "decision": decision,
        "payable_amount": payable,
        "fields": fields,
        "fraud_flags": fraud_flags,
    }
