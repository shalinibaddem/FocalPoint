from pathlib import Path
from decimal import Decimal

import fitz

from backend.app.extraction import extract_document_pages, extract_from_paths, extract_claim_fields


def test_clm001_representative_extraction() -> None:
    folder = Path("1797832538736-starr_claims_v1/claims/CLM001")
    result = extract_from_paths(sorted(folder.iterdir()))

    assert result["decision"] == "partial"
    assert result["payable_amount"] == Decimal("51300.00")
    assert result["fields"] == {
        "patient_name": "Geeta Menon",
        "admission_date": "2026-11-21",
        "discharge_date": "2026-11-27",
        "diagnosis": "Dengue fever",
        "total_billed": Decimal("51950.00"),
    }
    assert result["fraud_flags"] == []


def test_extract_document_pages_classifies_mixed_pdf_and_image(tmp_path, monkeypatch) -> None:
    pdf_path = tmp_path / "mixed.pdf"
    document = fitz.open()
    for text in (
        "Invoice Bill No 1001\nRoom Charges 5000\nTotal Amount 5000",
        "Discharge Summary\nDate of discharge 2026-01-02\nHospital course stable",
        "Unrecognized attachment text with enough content to avoid OCR fallback",
    ):
        page = document.new_page()
        page.insert_text((72, 72), text)
    document.save(pdf_path)
    document.close()

    image_path = tmp_path / "prescription.jpg"
    image_path.write_bytes(b"mock image")
    monkeypatch.setattr("backend.app.extraction._ocr_bytes", lambda _content: "Prescription Rx medication")

    pdf_pages = extract_document_pages(pdf_path)
    image_pages = extract_document_pages(image_path)

    assert [(page.page, page.document_type) for page in pdf_pages] == [
        (1, "bill"), (2, "discharge"), (3, "other")
    ]
    assert pdf_pages[0].source_file == "mixed.pdf"
    assert image_pages[0].source_file == "prescription.jpg"
    assert (image_pages[0].page, image_pages[0].document_type) == (1, "prescription")


def test_pdf_page_is_retained_when_ocr_fails(tmp_path, monkeypatch) -> None:
    pdf_path = tmp_path / "partial.pdf"
    document = fitz.open()
    document.new_page()
    document.new_page().insert_text((72, 72), "Discharge Summary\nDate of discharge 2026-01-02")
    document.save(pdf_path)
    document.close()

    def fail_ocr(_content: bytes) -> str:
        raise RuntimeError("OCR unavailable")

    monkeypatch.setattr("backend.app.extraction._ocr_bytes", fail_ocr)
    pages = extract_document_pages(pdf_path)

    assert len(pages) == 2
    assert pages[0].page == 1 and pages[0].text == ""
    assert pages[1].page == 2 and pages[1].document_type == "discharge"


def test_extracted_values_and_line_items_include_source_pages(tmp_path) -> None:
    pdf_path = tmp_path / "claim.pdf"
    document = fitz.open()
    first_page = document.new_page()
    first_page.insert_text(
        (72, 72),
        "Patient: Example Member\nAdmission date: 2026-01-01\n"
        "Diagnosis: Example condition\nDischarge date: 2026-01-03",
    )
    second_page = document.new_page()
    second_page.insert_text(
        (72, 72),
        "Invoice Bill No 1001\nRoom Charges | 5000.00\nMedicines | 1250.00\nTOTAL | 6250.00",
    )
    document.save(pdf_path)
    document.close()

    result = extract_from_paths([pdf_path])
    extraction = result["extraction"]
    evidence_by_field = {item["field"]: item for item in extraction["fields"]}

    assert evidence_by_field["patient_name"]["source"]["page"] == 1
    assert evidence_by_field["admission_date"]["source"]["page"] == 1
    assert evidence_by_field["total_billed"]["source"]["page"] == 2
    assert [(item["description"], item["amount"], item["source"]["page"])
            for item in extraction["line_items"]] == [
        ("Room Charges", "5000.00", 2),
        ("Medicines", "1250.00", 2),
    ]
    assert all(page["text"] == "" for page in extraction["pages"])


def test_claim_fields_normalize_ocr_name_spacing_joined_label_and_icd_suffix() -> None:
    fields = extract_claim_fields(["Patient: LalithaBhattCollected\nDiagnosis: Typhoid fever (A01 0)"])

    assert fields["patient_name"] == "Lalitha Bhatt"
    assert fields["diagnosis"] == "Typhoid fever"


def test_claim_fields_handle_pipe_separated_ocr_labels_and_lowercase_icd() -> None:
    fields = extract_claim_fields([
        "DISCHARGESUMMARY | Name: | 50years | Age: | 2026-11-21 | Date of admission: "
        "| 2026-11-27 | Date of discharge: | Pneumonia (j18.9) | Diagnosis:",
        "FINAL BILL | Patient: | VenkatPillai | Age/Sex: | TOTAL | 139,300.00",
    ])

    assert fields["patient_name"] == "Venkat Pillai"
    assert fields["diagnosis"] == "Pneumonia"
    assert fields["total_billed"] == Decimal("139300.00")


def test_claim_fields_take_next_segment_after_member_label() -> None:
    fields = extract_claim_fields(["Insurance card | Member: | Mohan Joshi | Policy No: | STH2402479"])

    assert fields["patient_name"] == "Mohan Joshi"
