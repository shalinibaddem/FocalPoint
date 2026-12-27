from __future__ import annotations

import re
from datetime import date
from difflib import SequenceMatcher
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import fitz
from PIL import Image, ImageOps

from backend.app.models import (
    ExtractedFieldEvidence,
    ExtractedLineItem,
    ExtractionPayload,
    PageExtraction,
    SourceReference,
)


_RAPID_OCR = None
_OCR_MAX_DIMENSION = 1800
_OCR_MAX_SOURCE_PIXELS = 100_000_000


def _ocr_engine():
    global _RAPID_OCR
    if _RAPID_OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _RAPID_OCR = RapidOCR()
    return _RAPID_OCR


def _ocr_bytes(content: bytes) -> str:
    # Keep OCR memory bounded for large phone photos and scanned PDF pages.
    # Original documents remain untouched in storage for officer review.
    with Image.open(BytesIO(content)) as source:
        if source.width * source.height > _OCR_MAX_SOURCE_PIXELS:
            raise ValueError("Image is too large to OCR safely")
        source.draft("RGB", (_OCR_MAX_DIMENSION, _OCR_MAX_DIMENSION))
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((_OCR_MAX_DIMENSION, _OCR_MAX_DIMENSION), Image.Resampling.LANCZOS)
        encoded = BytesIO()
        image.save(encoded, format="JPEG", quality=88)
        ocr_content = encoded.getvalue()
    result = _ocr_engine()(ocr_content)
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


def _normalize_name_candidate(value: str) -> str | None:
    # OCR often joins a name to the next field (for example, "VenkatPillaiCollected").
    value = re.split(
        r"(?i:\b(?:Age|DOB|Collected|Policy|Diagnosis|Date|Sex|IP\s*No)\b)"
        r"|(?<=[a-z])(?:Age|DOB|Collected|Policy|Diagnosis|Date|Sex|IP\s*No)\b",
        value,
        maxsplit=1,
    )[0]
    value = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", value)
    value = re.sub(r"\s+", " ", value).strip(" .:-|")
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{2,60}", value):
        return None
    # Names are expected to contain at least two tokens after CamelCase cleanup.
    if len(value.split()) < 2:
        return None
    return value


def _extract_patient_name(text: str) -> str | None:
    """Extract names from inline and OCR-split Patient/Member/Name labels."""
    segments = [segment.strip() for segment in re.split(r"[|\n]+", text) if segment.strip()]
    candidates: list[tuple[int, str]] = []
    label_priority = {"patient": 0, "member": 1, "name": 2}
    for index, segment in enumerate(segments):
        match = re.match(r"\s*(Patient|Member|Name)\s*:\s*(.*)$", segment, re.I)
        if not match:
            continue
        priority = label_priority[match.group(1).lower()]
        inline = match.group(2).strip()
        normalized = _normalize_name_candidate(inline) if inline else None
        if normalized:
            candidates.append((priority, normalized))
        elif index + 1 < len(segments):
            normalized = _normalize_name_candidate(segments[index + 1])
            if normalized:
                candidates.append((priority, normalized))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def extract_claim_fields(document_texts: list[str]) -> dict:
    text = "\n".join(document_texts)

    patient_name = _extract_patient_name(text)

    admitted_match = re.search(r"(?:Admitted|Date of admission|Admission date)[^0-9]*([0-9]{4}-[0-9]{2}-[0-9]{2})", text, re.I)
    discharged_match = re.search(r"(?:Discharged|Date of discharge|Discharge date)[^0-9]*([0-9]{4}-[0-9]{2}-[0-9]{2})", text, re.I)

    diagnosis_match = re.search(r"Diagnosis:[ \t]*(?:\|[ \t]*)?([^|\n]+)", text, re.I)
    diagnosis_value = diagnosis_match.group(1).strip() if diagnosis_match else None
    if not diagnosis_value:
        # Some OCR/layout orders place the value immediately before its label.
        segments = [segment.strip() for segment in re.split(r"[|\n]+", text) if segment.strip()]
        for index, segment in enumerate(segments):
            if re.fullmatch(r"Diagnosis\s*:\s*", segment, re.I) and index > 0:
                diagnosis_value = segments[index - 1]
                break
    diagnosis = None
    if diagnosis_value:
        diagnosis = re.sub(r"\s*\([A-Z]\s*\d{2,3}(?:\s*\.?\s*\d{1,2})?\)\s*$", "", diagnosis_value, flags=re.I)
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


def _identity_values(pages: list[PageExtraction]) -> tuple[list[tuple[str, PageExtraction]], list[tuple[int, PageExtraction]]]:
    names: list[tuple[str, PageExtraction]] = []
    ages: list[tuple[int, PageExtraction]] = []
    for page in pages:
        for match in re.finditer(r"\b(?:patient|member|insured|name)\s*[:|]\s*([A-Za-z][A-Za-z .'-]{2,60})", page.text, re.I):
            name = re.sub(r"\s+", " ", match.group(1)).strip(" .:-")
            normalized_name = _normalize_name_candidate(name)
            if normalized_name:
                names.append((normalized_name, page))
        for match in re.finditer(r"\b(?:age|age of patient)\s*[:|]\s*(\d{1,3})\s*(?:years?|yrs?)?\b", page.text, re.I):
            age = int(match.group(1))
            if 0 < age <= 120:
                ages.append((age, page))
    return names, ages


def _fraud_signals(
    pages: list[PageExtraction],
    fields: dict,
    line_items: list[dict],
    duplicate_files: list[dict] | None = None,
) -> tuple[list[str], list[dict]]:
    flags: list[str] = []
    evidence: list[dict] = []
    admission_raw = fields.get("admission_date")
    discharge_raw = fields.get("discharge_date")
    try:
        if admission_raw and discharge_raw and date.fromisoformat(discharge_raw) < date.fromisoformat(admission_raw):
            flags.append("impossible_dates")
            evidence.append({"flag": "impossible_dates", "admission_date": admission_raw, "discharge_date": discharge_raw})
    except ValueError:
        pass

    for duplicate in duplicate_files or []:
        flags.append("duplicate_bill")
        evidence.append({"flag": "duplicate_bill", **duplicate})

    text = "\n".join(page.text for page in pages).lower()
    # Do not treat partial OCR line capture as a mismatch. Only reconcile bills that
    # explicitly label their itemization as complete, or when extracted lines exceed total.
    complete_itemization = bool(re.search(r"\b(itemi[sz]ed bill|all bill items|line items total)\b", text))
    total = fields.get("total_billed")
    def item_value(item: object, key: str) -> object:
        return item.get(key) if isinstance(item, dict) else getattr(item, key)

    line_sum = sum((Decimal(str(item_value(item, "amount"))) for item in line_items), Decimal("0"))
    if total is not None and line_items:
        difference = abs(Decimal(str(total)) - line_sum)
        tolerance = max(Decimal("1.00"), Decimal(str(total)) * Decimal("0.01"))
        if (complete_itemization or line_sum > Decimal(str(total))) and difference > tolerance:
            flags.append("total_mismatch")
            evidence.append({
                "flag": "total_mismatch",
                "reported_total": str(total),
                "extracted_line_sum": str(line_sum),
                "difference": str(difference),
                "source_pages": sorted({
                    int(item_value(item_value(item, "source"), "page")) for item in line_items
                }),
            })

    names, ages = _identity_values(pages)
    distinct_names: list[tuple[str, PageExtraction]] = []
    for name, page in names:
        normalized = " ".join(name.casefold().split())
        def same_name(prior: str) -> bool:
            prior_normalized = " ".join(prior.casefold().split())
            return (
                normalized == prior_normalized
                or normalized.startswith(prior_normalized + " ")
                or prior_normalized.startswith(normalized + " ")
                or SequenceMatcher(None, normalized, prior_normalized).ratio() >= 0.8
            )
        if not any(same_name(prior) for prior, _ in distinct_names):
            distinct_names.append((name, page))
    distinct_ages = sorted({age for age, _ in ages})
    if len(distinct_names) > 1 or len(distinct_ages) > 1:
        flags.append("name_age_mismatch")
        evidence.append({
            "flag": "name_age_mismatch",
            "names": [{"value": name, "source_file": page.source_file, "page": page.page} for name, page in distinct_names],
            "ages": [{"value": age, "source_file": page.source_file, "page": page.page}
                     for age, page in ages if age in distinct_ages],
        })
    return list(dict.fromkeys(flags)), evidence


def extract_from_paths(paths: list[Path], duplicate_files: list[dict] | None = None) -> dict:
    page_records = [page for path in paths for page in extract_document_pages(path)]
    texts = [page.text for page in page_records]
    fields = extract_claim_fields(texts)

    extraction = _build_extraction_payload(page_records, fields)
    line_items = extraction["line_items"]
    fraud_flags, fraud_evidence = _fraud_signals(page_records, fields, line_items, duplicate_files)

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
        "fraud_evidence": fraud_evidence,
        "_page_texts": texts,
        "extraction": extraction,
    }
