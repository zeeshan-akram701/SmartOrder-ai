"""Use cases: create a request, build the draft, edit it, confirm it.

The API layer (app/api) only translates HTTP <-> these functions.
"""

import secrets
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.errors import AppError, NotFoundError
from app.models import DraftItem, IntegrationAttempt, OrderDraft, OrderRequest, ReviewEvent
from app.repositories.catalogue import load_entries, load_rules
from app.services.drafts.lines import LineData, apply_rules, line_from_parsed
from app.services.drafts.warnings import describe, has_blocking
from app.services.extraction.normalizer import normalize_text
from app.services.extraction.parser import parse_order_text
from app.services.integration.base import get_integration
from app.services.matching.matcher import CatalogueEntry, CatalogueMatcher
from app.services.units.registry import get_unit_registry


def _matcher(entries: list[CatalogueEntry], settings: Settings) -> CatalogueMatcher:
    return CatalogueMatcher(
        entries,
        auto_accept_score=settings.match_auto_accept_score,
        min_margin=settings.match_min_margin,
        candidate_min_score=settings.match_candidate_min_score,
        max_candidates=settings.match_max_candidates,
    )


def _new_order_number() -> str:
    return f"SO-{datetime.now(UTC):%y%m%d}-{secrets.token_hex(3).upper()}"


def _item_from_line(line: LineData, position: int) -> DraftItem:
    return DraftItem(
        position=position,
        source=line.source,
        raw_phrase=line.raw_phrase,
        product_phrase=line.product_phrase,
        product_id=line.product_id,
        match_status=line.match_status,
        confidence=line.confidence,
        candidates=line.candidates,
        quantity_original=line.quantity_original,
        unit_original=line.unit_original,
        unit_raw=line.unit_raw,
        quantity_normalized=line.quantity_normalized,
        unit_normalized=line.unit_normalized,
        rate=line.rate,
        note=line.note,
        warnings=line.warnings,
    )


def _snapshot(draft: OrderDraft) -> dict:
    """A small JSON copy of the draft for the audit trail."""
    return {
        "version": draft.version,
        "customer_name": draft.customer_name,
        "note": draft.note,
        "items": [
            {
                "id": str(i.id) if i.id else None,
                "raw_phrase": i.raw_phrase,
                "product_id": str(i.product_id) if i.product_id else None,
                "quantity_original": i.quantity_original,
                "unit_original": i.unit_original,
                "quantity_normalized": i.quantity_normalized,
                "unit_normalized": i.unit_normalized,
                "rate": i.rate,
                "note": i.note,
                "source": i.source,
            }
            for i in draft.items
        ],
    }


# ---------------------------------------------------------------- create


def create_text_request(
    db: Session, settings: Settings, text: str, language_hint: str | None, source: str
) -> tuple[OrderRequest, OrderDraft]:
    if not text.strip():
        raise AppError("VALIDATION_ERROR", "Please type an order first.", 422,
                       [{"field": "text", "reason": "empty"}])

    request = OrderRequest(
        owner_id=settings.demo_user_id,
        input_type="text",
        status="processing",
        language_hint=language_hint,
        source=source,
        raw_text=text,
        normalized_text=normalize_text(text),
    )
    db.add(request)
    db.flush()
    draft = build_draft(db, settings, request, text)
    return request, draft


def build_draft(db: Session, settings: Settings, request: OrderRequest, text: str) -> OrderDraft:
    """Parse text into draft lines for this request (typed text or an approved transcript)."""
    units = get_unit_registry()
    rules = load_rules(db)
    matcher = _matcher(load_entries(db), settings)
    lines = []
    ignored = []
    for parsed in parse_order_text(text, units):
        line = line_from_parsed(parsed, matcher, units, rules)
        # A line with no quantity that looks like no product at all is probably a
        # heading or a scribble ("Date", "aaj ka saman"). Skip it, but show it to the user.
        if parsed.quantity is None and not line.candidates:
            ignored.append(parsed.raw_phrase)
            continue
        lines.append(line)

    draft = OrderDraft(request_id=request.id, order_number=_new_order_number(), version=1,
                       status="draft", ignored_phrases=ignored or None)
    draft.items = [_item_from_line(line, pos) for pos, line in enumerate(lines)]
    db.add(draft)
    request.status = "review_required"
    db.flush()
    db.add(ReviewEvent(draft_id=draft.id, actor_id="smartorder-ai", action="ai_draft_created",
                       before_json=None, after_json=_snapshot(draft)))
    db.commit()
    return draft


# ---------------------------------------------------------------- read


def get_request(db: Session, settings: Settings, request_id: uuid.UUID) -> OrderRequest:
    request = db.get(OrderRequest, request_id)
    if request is None or request.owner_id != settings.demo_user_id:
        raise NotFoundError("Order request")
    return request


def get_draft(db: Session, settings: Settings, draft_id: uuid.UUID) -> OrderDraft:
    draft = db.scalar(
        select(OrderDraft)
        .where(OrderDraft.id == draft_id)
        # populate_existing: always re-read from the DB, so edited lines show
        # their new product instead of a stale cached one.
        .execution_options(populate_existing=True)
        .options(selectinload(OrderDraft.items).selectinload(DraftItem.product),
                 selectinload(OrderDraft.request))
    )
    if draft is None or draft.request.owner_id != settings.demo_user_id:
        raise NotFoundError("Draft")
    return draft


def list_requests(db: Session, settings: Settings, limit: int = 10) -> list[OrderRequest]:
    return list(
        db.scalars(
            select(OrderRequest)
            .where(OrderRequest.owner_id == settings.demo_user_id)
            .options(selectinload(OrderRequest.draft).selectinload(OrderDraft.items))
            .order_by(OrderRequest.created_at.desc())
            .limit(limit)
        ).all()
    )


def latest_integration(db: Session, draft_id: uuid.UUID) -> IntegrationAttempt | None:
    return db.scalar(
        select(IntegrationAttempt)
        .where(IntegrationAttempt.draft_id == draft_id)
        .order_by(IntegrationAttempt.created_at.desc())
    )


# ---------------------------------------------------------------- edit


def update_draft(db: Session, settings: Settings, draft_id: uuid.UUID, payload) -> OrderDraft:
    draft = get_draft(db, settings, draft_id)
    if draft.status == "confirmed":
        raise AppError("DRAFT_CONFIRMED", "This order is already confirmed and can't be edited.", 409)
    if payload.version is not None and payload.version != draft.version:
        raise AppError("VERSION_CONFLICT", "This draft was changed somewhere else. Reload and try again.", 409)

    before = _snapshot(draft)
    units = get_unit_registry()
    rules = load_rules(db)
    entries = {e.product_id: e for e in load_entries(db)}
    existing = {item.id: item for item in draft.items}

    errors = []
    for idx, incoming in enumerate(payload.items):
        if incoming.id is not None and incoming.id not in existing:
            errors.append({"field": f"items[{idx}].id", "reason": "unknown_item"})
        if incoming.product_id is not None and incoming.product_id not in entries:
            errors.append({"field": f"items[{idx}].product_id", "reason": "unknown_product"})
    if errors:
        raise AppError("VALIDATION_ERROR", "Some lines refer to unknown items or products.", 422, errors)

    new_items: list[DraftItem] = []
    for pos, incoming in enumerate(payload.items):
        old = existing.get(incoming.id) if incoming.id else None
        product = entries.get(incoming.product_id) if incoming.product_id else None
        unit = incoming.unit_original.strip().lower() if incoming.unit_original else None
        if unit and not units.is_known(unit):
            unit = units.lookup(unit) or unit

        if old is not None:
            # Keep what the AI saw (raw phrase, candidates) and update the rest.
            if incoming.product_id != old.product_id:
                match_status = "user_selected" if incoming.product_id else "unmatched"
            else:
                match_status = old.match_status
            line = LineData(
                raw_phrase=old.raw_phrase, product_phrase=old.product_phrase,
                product_id=incoming.product_id, match_status=match_status,
                confidence=old.confidence, candidates=old.candidates,
                quantity_original=incoming.quantity_original, unit_original=unit,
                unit_raw=old.unit_raw if unit == old.unit_original else None,
                note=incoming.note, rate=incoming.rate, source=old.source,
            )
        else:
            line = LineData(
                raw_phrase=None, product_phrase=None, product_id=incoming.product_id,
                match_status="user_selected" if incoming.product_id else "unmatched",
                confidence=None, candidates=[], quantity_original=incoming.quantity_original,
                unit_original=unit, unit_raw=None, note=incoming.note, rate=incoming.rate,
                source="user",
            )
        apply_rules(line, product, units, rules)
        item = old or DraftItem()
        for key, value in vars(_item_from_line(line, pos)).items():
            if not key.startswith("_"):
                setattr(item, key, value)
        new_items.append(item)

    draft.items = new_items
    draft.customer_name = (payload.customer_name or "").strip() or None
    draft.note = (payload.note or "").strip() or None
    draft.version += 1
    db.flush()
    db.add(ReviewEvent(draft_id=draft.id, actor_id=settings.demo_user_id, action="edited",
                       before_json=before, after_json=_snapshot(draft)))
    db.commit()
    return get_draft(db, settings, draft_id)


# ---------------------------------------------------------------- confirm


def confirm_draft(
    db: Session, settings: Settings, draft_id: uuid.UUID, idempotency_key: str | None
) -> tuple[OrderDraft, IntegrationAttempt]:
    draft = get_draft(db, settings, draft_id)

    if draft.status == "confirmed":
        # Pressing confirm twice must not create a second order.
        attempt = latest_integration(db, draft.id)
        if attempt is not None:
            return draft, attempt

    if not draft.items:
        raise AppError("VALIDATION_ERROR", "The order has no lines. Add at least one item.", 422,
                       [{"field": "items", "reason": "empty"}])
    problems = [
        {"field": f"items[{i}]", "reason": code}
        for i, item in enumerate(draft.items)
        for code in item.warnings
        if has_blocking([code])
    ]
    if problems:
        raise AppError("VALIDATION_ERROR", "One or more order lines need attention.", 422, problems)

    key = idempotency_key or f"draft-{draft.id}"
    existing = db.scalar(select(IntegrationAttempt).where(IntegrationAttempt.idempotency_key == key))
    if existing is not None:
        return draft, existing

    before = _snapshot(draft)
    draft.status = "confirmed"
    draft.confirmed_at = datetime.now(UTC)
    draft.request.status = "confirmed"

    result = get_integration(settings).submit_confirmed_order(confirmed_payload(draft), key)
    attempt = IntegrationAttempt(
        draft_id=draft.id, idempotency_key=key, target=result.target, status=result.status,
        response_metadata={"message": result.message, "external_order_id": result.external_order_id},
    )
    db.add(attempt)
    db.add(ReviewEvent(draft_id=draft.id, actor_id=settings.demo_user_id, action="confirmed",
                       before_json=before, after_json=_snapshot(draft)))
    db.commit()
    return get_draft(db, settings, draft_id), attempt


def confirmed_payload(draft: OrderDraft) -> dict:
    """The clean payload a commerce system (MaalHub) would receive."""
    return {
        "order_number": draft.order_number,
        "customer_name": draft.customer_name,
        "items": [
            {
                "product_id": str(i.product_id),
                "sku": i.product.sku if i.product else None,
                "quantity": i.quantity_original,
                "unit": i.unit_original,
                "quantity_normalized": i.quantity_normalized,
                "unit_normalized": i.unit_normalized,
                "raw_phrase": i.raw_phrase,
                "note": i.note,
            }
            for i in draft.items
        ],
    }


# ---------------------------------------------------------------- output


def draft_to_dict(draft: OrderDraft, attempt: IntegrationAttempt | None) -> dict:
    items = []
    total = 0.0
    any_rate = False
    blocking = 0
    for item in draft.items:
        amount = None
        if item.rate is not None and item.quantity_original is not None:
            amount = round(item.rate * item.quantity_original, 2)
            total += amount
            any_rate = True
        if has_blocking(item.warnings):
            blocking += 1
        p = item.product
        items.append({
            "id": item.id, "position": item.position, "source": item.source,
            "raw_phrase": item.raw_phrase, "product_phrase": item.product_phrase,
            "product_id": item.product_id,
            "product": None if p is None else {
                "id": p.id, "sku": p.sku, "name": p.canonical_name, "name_urdu": p.name_urdu,
                "category": p.category, "default_unit": p.default_unit,
            },
            "match_status": item.match_status, "confidence": item.confidence,
            "candidates": item.candidates or [],
            "quantity_original": item.quantity_original, "unit_original": item.unit_original,
            "unit_raw": item.unit_raw, "quantity_normalized": item.quantity_normalized,
            "unit_normalized": item.unit_normalized, "rate": item.rate, "amount": amount,
            "note": item.note, "warnings": describe(item.warnings or []),
        })
    integration = None
    if attempt is not None:
        integration = {"target": attempt.target, "status": attempt.status,
                       "message": (attempt.response_metadata or {}).get("message")}
    return {
        "id": draft.id, "request_id": draft.request_id, "order_number": draft.order_number,
        "version": draft.version, "status": draft.status, "customer_name": draft.customer_name,
        "note": draft.note, "source_text": draft.request.raw_text if draft.request else None,
        "input_type": draft.request.input_type if draft.request else "text",
        "ignored_phrases": draft.ignored_phrases or [],
        "items": items,
        "can_confirm": draft.status == "draft" and bool(items) and blocking == 0,
        "blocking_issue_count": blocking,
        "total_amount": round(total, 2) if any_rate else None,
        "created_at": draft.created_at, "updated_at": draft.updated_at,
        "confirmed_at": draft.confirmed_at, "integration": integration,
    }


def request_to_dict(request: OrderRequest) -> dict:
    draft = request.draft
    return {
        "id": request.id, "input_type": request.input_type, "status": request.status,
        "language_hint": request.language_hint, "source": request.source,
        "raw_text": request.raw_text, "created_at": request.created_at,
        "draft_id": draft.id if draft else None,
        "order_number": draft.order_number if draft else None,
        "item_count": len(draft.items) if draft else 0,
        "customer_name": draft.customer_name if draft else None,
        "error_code": request.error_code,
    }


def delete_request(db: Session, settings: Settings, request_id: uuid.UUID) -> None:
    """Delete one order completely: request, draft, lines, history and uploaded file.

    Works for drafts and confirmed orders (the owner asked to be able to clear both).
    The only exception: an order already handed to MaalHub stays, because MaalHub
    is the real record then and deleting our copy would not cancel it there.
    """
    request = get_request(db, settings, request_id)
    draft = request.draft
    if draft is not None:
        sent = db.scalar(
            select(IntegrationAttempt.id)
            .where(IntegrationAttempt.draft_id == draft.id, IntegrationAttempt.status == "succeeded")
            .limit(1)
        )
        if sent is not None:
            raise AppError("ORDER_ALREADY_SENT", "This order was already sent to MaalHub and cannot be deleted here.",
                           status_code=409)
        # These two tables have no ORM relationship, so remove their rows by hand
        # (SQLite in tests does not run the database's ON DELETE CASCADE).
        for model in (ReviewEvent, IntegrationAttempt):
            for row in db.scalars(select(model).where(model.draft_id == draft.id)):
                db.delete(row)
        db.delete(draft)  # its lines go with it (cascade on OrderDraft.items)
    files = [a.storage_key for a in request.assets]
    db.delete(request)  # assets and transcripts go with it
    db.commit()
    # Remove the voice note / photo from disk only after the database delete worked.
    folder = Path(settings.upload_dir).resolve()
    for key in files:
        path = (folder / key).resolve()
        if path.parent == folder:  # never touch anything outside the upload folder
            path.unlink(missing_ok=True)
