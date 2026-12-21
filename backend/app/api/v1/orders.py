import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.schemas.order import (
    DraftConfirm,
    DraftOut,
    DraftUpdate,
    OrderRequestCreate,
    OrderRequestOut,
    OrderRequestWithDraft,
)
from app.services import order_service as svc

router = APIRouter(tags=["orders"])


@router.post("/order-requests", response_model=OrderRequestWithDraft, status_code=status.HTTP_201_CREATED)
def create_order_request(
    body: OrderRequestCreate, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> dict:
    """Send typed order text. Returns the saved request and the AI draft to review."""
    request, draft = svc.create_text_request(db, settings, body.text, body.language_hint, body.source)
    draft = svc.get_draft(db, settings, draft.id)
    return {"request": svc.request_to_dict(request), "draft": svc.draft_to_dict(draft, None)}


@router.get("/order-requests", response_model=list[OrderRequestOut])
def list_order_requests(
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    return [svc.request_to_dict(r) for r in svc.list_requests(db, settings, limit)]


@router.get("/order-requests/{request_id}", response_model=OrderRequestOut)
def get_order_request(
    request_id: uuid.UUID, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> dict:
    return svc.request_to_dict(svc.get_request(db, settings, request_id))


@router.delete("/order-requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order_request(
    request_id: uuid.UUID, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> None:
    """Delete an order (draft or confirmed) with its lines, history and uploaded file."""
    svc.delete_request(db, settings, request_id)


@router.get("/order-requests/{request_id}/draft", response_model=DraftOut)
def get_request_draft(
    request_id: uuid.UUID, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> dict:
    request = svc.get_request(db, settings, request_id)
    if request.draft is None:
        raise NotFoundError("Draft")
    draft = svc.get_draft(db, settings, request.draft.id)
    return svc.draft_to_dict(draft, svc.latest_integration(db, draft.id))


@router.get("/drafts/{draft_id}", response_model=DraftOut)
def get_draft(
    draft_id: uuid.UUID, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> dict:
    draft = svc.get_draft(db, settings, draft_id)
    return svc.draft_to_dict(draft, svc.latest_integration(db, draft.id))


@router.patch("/drafts/{draft_id}", response_model=DraftOut)
def update_draft(
    draft_id: uuid.UUID,
    body: DraftUpdate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Save the user's edits. Send the full list of lines; missing lines are removed."""
    draft = svc.update_draft(db, settings, draft_id, body)
    return svc.draft_to_dict(draft, None)


@router.post("/drafts/{draft_id}/confirm", response_model=DraftOut)
def confirm_draft(
    draft_id: uuid.UUID,
    body: DraftConfirm,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """The user explicitly confirms. Blocked while any line still needs attention."""
    draft, attempt = svc.confirm_draft(db, settings, draft_id, body.idempotency_key)
    return svc.draft_to_dict(draft, attempt)
