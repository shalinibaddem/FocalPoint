from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import fitz

from backend.app.models import (
    ExtractedFieldEvidence,
    ExtractedLineItem,
    ExtractionPayload,
    PageExtraction,
    SourceReference,
)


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


def _classify_page(text: str) -> str:
    normalized = text.lower()
    patterns = (
        ("discharge", r"discharge summary|date of discharge|discharged on|hospital course"),
        ("prescription", r"prescription|\brx\b|medication|dosage|take .* daily"),
        ("id", r"aadhaar|aadhar|identity card|date of birth|government of india"),
        ("bill", r"invoice|bill no|bill number|total amount|amount payable|room charges|bill summary"),
    )
    for document_type, pattern in patterns:
        if re.search(pattern, normalized):
            return document_type
    return "other"


def extract_document_pages(path: Path) -> list[PageExtraction]:
    """Extract text page-by-page, preserving source identity and a heuristic class."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with fitz.open(path) as document:
            pages: list[PageExtraction] = []
            for page_number, page in enumerate(document, start=1):
                try:
                    text = page.get_text("text").strip()
                    if len(text) < 40:
                        pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                        text = _ocr_bytes(pixmap.tobytes("png")).strip()
                except Exception:
                    # Preserve the page entry even when OCR/rendering fails so it can be reviewed.
                    text = ""
                pages.append(PageExtraction(
                    source_file=path.name,
                    page=page_number,
                    document_type=_classify_page(text),
                    text=text,
                ))
            return pages

    try:
        text = _ocr_bytes(path.read_bytes()).strip()
    except Exception:
        text = ""
    return [PageExtraction(
        source_file=path.name,
        page=1,
        document_type=_classify_page(text),
        text=text,
    )]


def extract_document_text(path: Path) -> str:
    """Compatibility helper returning page-aware extraction as flattened text."""
    return "\n".join(page.text for page in extract_document_pages(path))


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


def _source_page(field_name: str, value: str | Decimal, pages: list[PageExtraction]) -> PageExtraction | None:
    for page in pages:
        page_fields = extract_claim_fields([page.text])
        if page_fields.get(field_name) == value:
            return page
    return None


def _extract_line_items(pages: list[PageExtraction]) -> list[ExtractedLineItem]:
    items: list[ExtractedLineItem] = []
    amount_pattern = re.compile(r"^(?:₹|Rs\.?\s*)?([0-9][0-9,]*(?:\.\d{1,2})?)$", re.I)
    excluded = {"total", "grand total", "subtotal", "amount payable", "amount paid", "balance"}
    for page in pages:
        for line in page.text.splitlines():
            parts = re.split(r"\s*\|\s*|:\s*|\s{2,}", line.strip())
            if len(parts) < 2:
                continue
            description = re.sub(r"\s+", " ", " ".join(parts[:-1])).strip(" .:|-₹")
            match = amount_pattern.fullmatch(parts[-1].strip())
            if not match:
                continue
            if description.lower() in excluded or re.search(
                r"\b(date|admission|discharge|dob|invoice|bill\s*(?:no|number))\b",
                description,
                re.I,
            ):
                continue
            if len(description) < 3 or not re.search(r"[A-Za-z]", description):
                continue
            amount = _money(match.group(1))
            if amount is None:
                continue
            items.append(ExtractedLineItem(
                description=description,
                amount=amount,
                source=SourceReference(source_file=page.source_file, page=page.page),
            ))
    return items


def _build_extraction_payload(pages: list[PageExtraction], fields: dict) -> dict:
    evidence: list[ExtractedFieldEvidence] = []
    for field_name, value in fields.items():
        if value is None:
            continue
        source_page = _source_page(field_name, value, pages)
        if source_page is None:
            continue
        evidence.append(ExtractedFieldEvidence(
            field=field_name,
            value=value,
            confidence=0.75,
            source=SourceReference(source_file=source_page.source_file, page=source_page.page),
        ))

    payload = ExtractionPayload(
        pages=[page.model_copy(update={"text": ""}) for page in pages],
        fields=evidence,
        line_items=_extract_line_items(pages),
    )
    return payload.model_dump(mode="json")


def extract_from_paths(paths: list[Path]) -> dict:
    page_records = [page for path in paths for page in extract_document_pages(path)]
    texts = [page.text for page in page_records]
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
        "extraction": _build_extraction_payload(page_records, fields),
    }
