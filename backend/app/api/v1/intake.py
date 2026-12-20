import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.schemas.order import IntakeOut, OrderRequestWithDraft, TranscriptConfirm
from app.services import intake_service as intake
from app.services import order_service as svc

router = APIRouter(tags=["voice & photo"])


def _intake_out(request) -> dict:
    return {
        "request": svc.request_to_dict(request),
        "transcript": intake.transcript_dict(intake.latest_transcript(request)),
        "draft_id": request.draft.id if request.draft else None,
    }


@router.post("/order-requests/upload", response_model=IntakeOut, status_code=status.HTTP_201_CREATED)
def upload(
    input_type: str = Form(..., description="voice or image"),
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None, description="ur, en or empty for auto"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Upload a voice note or a photo. Returns what the machine heard/read, for the user to check.

    Runs speech-to-text / OCR right away on this laptop (a few seconds)."""
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    request = intake.upload_and_transcribe(
        db, settings, input_type, data, file.filename, (language_hint or None)
    )
    return _intake_out(request)


@router.get("/order-requests/{request_id}/transcript", response_model=IntakeOut)
def get_transcript(
    request_id: uuid.UUID, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> dict:
    return _intake_out(svc.get_request(db, settings, request_id))


@router.post("/order-requests/{request_id}/process", response_model=OrderRequestWithDraft)
def process(
    request_id: uuid.UUID,
    body: TranscriptConfirm,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Turn the checked transcript into an order draft (same parser as typed orders)."""
    request = svc.get_request(db, settings, request_id)
    if request.draft is not None:
        raise AppError("ALREADY_PROCESSED", "This request already has a draft.", 409)
    if request.status != "transcript_review":
        raise AppError("NOT_READY", "There is no transcript to process for this request.", 409)
    text = body.text.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "The text is empty.", 422, [{"field": "text", "reason": "empty"}])
    intake.mark_text_confirmed(request, text)
    draft = svc.build_draft(db, settings, request, text)
    draft = svc.get_draft(db, settings, draft.id)
    return {"request": svc.request_to_dict(request), "draft": svc.draft_to_dict(draft, None)}


@router.get("/order-requests/{request_id}/asset")
def get_asset(
    request_id: uuid.UUID, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
):
    """The uploaded photo or voice note, so the user can look/listen while checking the text."""
    from pathlib import Path

    from fastapi.responses import FileResponse

    from app.core.errors import NotFoundError

    request = svc.get_request(db, settings, request_id)
    if not request.assets:
        raise NotFoundError("File")
    asset = request.assets[0]
    folder = Path(settings.upload_dir).resolve()
    path = (folder / asset.storage_key).resolve()
    if folder not in path.parents or not path.exists():  # never serve outside the upload folder
        raise NotFoundError("File")
    return FileResponse(path, media_type=asset.mime_type, headers={"Cache-Control": "private, max-age=3600"})
