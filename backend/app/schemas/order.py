"""Shapes of the JSON that goes in and out of the API (Pydantic models)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    name: str
    name_urdu: str | None
    category: str
    default_unit: str


class UnitOut(BaseModel):
    code: str
    label: str
    label_ur: str


class CandidateOut(BaseModel):
    product_id: uuid.UUID
    name: str
    name_urdu: str | None
    score: float
    reason: str


class WarningOut(BaseModel):
    code: str
    message: str
    blocking: bool


class DraftItemOut(BaseModel):
    id: uuid.UUID
    position: int
    source: str
    raw_phrase: str | None
    product_phrase: str | None
    product_id: uuid.UUID | None
    product: ProductOut | None
    match_status: str
    confidence: float | None
    candidates: list[CandidateOut]
    quantity_original: float | None
    unit_original: str | None
    unit_raw: str | None
    quantity_normalized: float | None
    unit_normalized: str | None
    rate: float | None
    amount: float | None
    note: str | None
    warnings: list[WarningOut]


class IntegrationOut(BaseModel):
    target: str
    status: str
    message: str | None = None


class DraftOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    order_number: str
    version: int
    status: str
    customer_name: str | None
    note: str | None
    source_text: str | None
    input_type: str = "text"
    ignored_phrases: list[str] = []
    items: list[DraftItemOut]
    can_confirm: bool
    blocking_issue_count: int
    total_amount: float | None
    created_at: datetime
    updated_at: datetime
    confirmed_at: datetime | None
    integration: IntegrationOut | None


class OrderRequestCreate(BaseModel):
    input_type: Literal["text"] = "text"
    text: str = Field(min_length=1, max_length=4000)
    language_hint: str | None = Field(default=None, max_length=16)
    source: str = Field(default="web", max_length=32)


class OrderRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    input_type: str
    status: str
    language_hint: str | None
    source: str
    raw_text: str | None
    created_at: datetime
    draft_id: uuid.UUID | None = None
    order_number: str | None = None
    item_count: int = 0
    customer_name: str | None = None
    error_code: str | None = None


class TranscriptOut(BaseModel):
    id: uuid.UUID
    source_type: str  # speech | ocr
    raw_text: str  # exactly what the model produced
    suggested_text: str  # after automatic clean-up; the user edits this
    provider: str
    model: str | None
    language: str | None
    confidence: float | None
    duration_seconds: float | None
    created_at: datetime


class IntakeOut(BaseModel):
    request: OrderRequestOut
    transcript: TranscriptOut | None
    draft_id: uuid.UUID | None = None


class TranscriptConfirm(BaseModel):
    text: str = Field(min_length=1, max_length=4000, description="The text the user checked and approved.")


class OrderRequestWithDraft(BaseModel):
    request: OrderRequestOut
    draft: DraftOut


class DraftItemIn(BaseModel):
    id: uuid.UUID | None = None  # omit for a new line the user added
    product_id: uuid.UUID | None = None
    quantity_original: float | None = Field(default=None, ge=0, le=1_000_000)
    unit_original: str | None = Field(default=None, max_length=32)
    rate: float | None = Field(default=None, ge=0, le=100_000_000)
    note: str | None = Field(default=None, max_length=500)


class DraftUpdate(BaseModel):
    version: int | None = Field(
        default=None, description="Version you edited. If someone saved in between you get a conflict."
    )
    customer_name: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    items: list[DraftItemIn] = Field(max_length=200)


class DraftConfirm(BaseModel):
    confirmed: Literal[True] = Field(description="Must be true: the user explicitly confirms the order.")
    idempotency_key: str | None = Field(default=None, max_length=128)
