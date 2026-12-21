from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ClaimDocument(BaseModel):
    claim_id: str = Field(min_length=1)
    policy_number: str = Field(min_length=1)
    files: list[str]
    network: bool = False


class ExtractedFields(BaseModel):
    patient_name: str | None = None
    admission_date: str | None = None
    discharge_date: str | None = None
    diagnosis: str | None = None
    total_billed: Decimal | None = None


class ClaimResult(BaseModel):
    decision: Literal["approve", "partial", "reject", "query"]
    payable_amount: Decimal
    fields: ExtractedFields
    fraud_flags: list[str]


class ClaimStatusResponse(BaseModel):
    status: Literal["queued", "processing", "ready", "failed"]
    result: ClaimResult | None = None
    error: str | None = None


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
