from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ClaimDocument(BaseModel):
    claim_id: str = Field(min_length=1)
    policy_number: str = Field(min_length=1)
    files: list[str]
    network: bool | None = None


class ExtractedFields(BaseModel):
    patient_name: str | None = None
    admission_date: str | None = None
    discharge_date: str | None = None
    diagnosis: str | None = None
    total_billed: Decimal | None = None


DocumentType = Literal["bill", "discharge", "prescription", "id", "other"]


class SourceReference(BaseModel):
    source_file: str
    page: int = Field(ge=1)
    bounding_box: tuple[float, float, float, float] | None = None


class PageExtraction(BaseModel):
    source_file: str
    page: int = Field(ge=1)
    document_type: DocumentType = "other"
    text: str = ""


class ExtractedFieldEvidence(BaseModel):
    field: str
    value: str | Decimal
    confidence: float = Field(ge=0, le=1)
    source: SourceReference


class ExtractedLineItem(BaseModel):
    description: str
    amount: Decimal
    source: SourceReference


class ExtractionPayload(BaseModel):
    pages: list[PageExtraction] = Field(default_factory=list)
    fields: list[ExtractedFieldEvidence] = Field(default_factory=list)
    line_items: list[ExtractedLineItem] = Field(default_factory=list)


class ProcessingProgress(BaseModel):
    stage: str = "queued"
    percent: int = Field(default=0, ge=0, le=100)
    message: str | None = None


class ClaimResult(BaseModel):
    decision: Literal["approve", "partial", "reject", "query"]
    payable_amount: Decimal
    fields: ExtractedFields
    fraud_flags: list[str]
    claim_type: Literal["inpatient", "daycare"] = "inpatient"


class ClaimStatusResponse(BaseModel):
    status: Literal["queued", "processing", "ready", "failed"]
    result: ClaimResult | None = None
    error: str | None = None
    progress: ProcessingProgress | None = None
    extraction: ExtractionPayload | None = None
    adjudication: dict | None = None


class EvalSubmitResponse(BaseModel):
    status_url: str


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    database: bool
    storage: bool


class ClaimRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    claim_id: str
    policy_number: str
    status: str
    result_json: dict | None = None
    error: str | None = None


class OfficerActionRequest(BaseModel):
    action: Literal["approve", "reject", "query", "override"]
    decision: Literal["approve", "partial", "reject", "query"] | None = None
    payable_amount: Decimal | None = Field(default=None, ge=0)
    reason: str = Field(min_length=3, max_length=2000)
    # Retained for backwards compatibility. The API ignores this value and
    # records the authenticated actor resolved from the bearer credential.
    performed_by: str | None = Field(default=None, max_length=128)


class NetworkStatusUpdate(BaseModel):
    network: bool
    reason: str = Field(min_length=3, max_length=2000)
