"""Order intake tables: request -> draft -> items -> review history."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow


class OrderRequest(Base):
    """One thing the user sent us (typed text now; voice/image later)."""

    __tablename__ = "order_requests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[str] = mapped_column(String(64), index=True)
    input_type: Mapped[str] = mapped_column(String(16))  # text | voice | image
    status: Mapped[str] = mapped_column(String(32), index=True)
    language_hint: Mapped[str | None] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(32), default="web")
    raw_text: Mapped[str | None] = mapped_column(Text)  # exactly what the user typed
    normalized_text: Mapped[str | None] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    draft: Mapped["OrderDraft | None"] = relationship(back_populates="request", uselist=False)
    assets: Mapped[list["InputAsset"]] = relationship(back_populates="request", cascade="all, delete-orphan")
    transcripts: Mapped[list["Transcript"]] = relationship(
        back_populates="request", cascade="all, delete-orphan", order_by="Transcript.created_at"
    )


class InputAsset(Base):
    """An uploaded voice note or photo. The file lives on disk (UPLOAD_DIR), not in the DB."""

    __tablename__ = "input_assets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_requests.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16))  # audio | image
    storage_key: Mapped[str] = mapped_column(String(300))  # safe generated file name
    original_filename: Mapped[str | None] = mapped_column(String(300))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    checksum_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    request: Mapped[OrderRequest] = relationship(back_populates="assets")


class Transcript(Base):
    """Text that speech-to-text or OCR read from an asset, before the user corrects it."""

    __tablename__ = "transcripts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_requests.id", ondelete="CASCADE"), index=True
    )
    source_type: Mapped[str] = mapped_column(String(16))  # speech | ocr
    raw_text: Mapped[str] = mapped_column(Text)  # exactly what the model produced
    corrected_text: Mapped[str | None] = mapped_column(Text)  # after automatic clean-up
    provider: Mapped[str] = mapped_column(String(64))
    model: Mapped[str | None] = mapped_column(String(100))
    language: Mapped[str | None] = mapped_column(String(16))
    confidence: Mapped[float | None] = mapped_column(Float)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    metadata_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    request: Mapped[OrderRequest] = relationship(back_populates="transcripts")


class OrderDraft(Base):
    """The editable order the AI proposes. It is NOT a real order until confirmed."""

    __tablename__ = "order_drafts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_requests.id", ondelete="CASCADE"), unique=True
    )
    order_number: Mapped[str] = mapped_column(String(32), unique=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | confirmed
    customer_name: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)
    # Bits of the message that did not look like an order line (e.g. a heading).
    ignored_phrases: Mapped[list | None] = mapped_column(JSON)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    request: Mapped[OrderRequest] = relationship(back_populates="draft")
    items: Mapped[list["DraftItem"]] = relationship(
        back_populates="draft", cascade="all, delete-orphan", order_by="DraftItem.position"
    )


class DraftItem(Base):
    """One line of the order. Raw values are kept next to normalized ones."""

    __tablename__ = "draft_items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    draft_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_drafts.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(8), default="ai")  # ai | user

    raw_phrase: Mapped[str | None] = mapped_column(Text)  # e.g. "2 ture cheeni"
    product_phrase: Mapped[str | None] = mapped_column(String(200))  # e.g. "cheeni"
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("catalogue_products.id", ondelete="SET NULL")
    )
    match_status: Mapped[str] = mapped_column(String(16))  # matched|ambiguous|unmatched|user_selected
    confidence: Mapped[float | None] = mapped_column(Float)
    candidates: Mapped[list] = mapped_column(JSON, default=list)

    quantity_original: Mapped[float | None] = mapped_column(Float)
    unit_original: Mapped[str | None] = mapped_column(String(32))
    unit_raw: Mapped[str | None] = mapped_column(String(64))  # spelling as typed: "ture"
    quantity_normalized: Mapped[float | None] = mapped_column(Float)
    unit_normalized: Mapped[str | None] = mapped_column(String(32))

    rate: Mapped[float | None] = mapped_column(Float)  # optional price per unit, typed by user
    note: Mapped[str | None] = mapped_column(String(500))
    warnings: Mapped[list] = mapped_column(JSON, default=list)

    draft: Mapped[OrderDraft] = relationship(back_populates="items")
    product = relationship("CatalogueProduct")


class ReviewEvent(Base):
    """Audit trail: what the AI proposed, what the user changed, when it was confirmed."""

    __tablename__ = "review_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    draft_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_drafts.id", ondelete="CASCADE"), index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(32))  # ai_draft_created | edited | confirmed
    before_json: Mapped[dict | None] = mapped_column(JSON)
    after_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class IntegrationAttempt(Base):
    """Hand-off of a confirmed order to MaalHub (or 'not_configured' for now)."""

    __tablename__ = "integration_attempts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    draft_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_drafts.id", ondelete="CASCADE"), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    target: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))  # not_configured|pending|succeeded|failed
    response_metadata: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
