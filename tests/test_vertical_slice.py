from pathlib import Path
from decimal import Decimal

from backend.app.extraction import extract_from_paths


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
