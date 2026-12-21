# CLM001 Representative Vertical Slice

## Pipeline

`POST /api/eval/claims` persists a queued job and starts background processing. The worker downloads or resolves each file, stores a SHA-256 addressed copy, renders OCR as needed and persists `processing`, then `ready` or `failed` status.

PDFs use native text first and render/OCR fallback. JPG documents use OCR. No external model or document text is required for the extraction result.

## CLM001 result

The representative claim extracted:

- Patient: Geeta Menon
- Admission: 2026-11-21
- Discharge: 2026-11-27
- Diagnosis: Dengue fever
- Total billed: INR 51,950
- Clause 5.1 deductions: diet charges for attendant 400 plus gloves 250
- Payable: INR 51,300
- Decision: partial

The result matches the gold-set payable amount while extraction is independently derived from the claim documents.
