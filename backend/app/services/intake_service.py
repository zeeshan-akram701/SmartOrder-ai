"""Voice and photo intake.

Flow (two steps, so a human can fix what the machine heard or read):
  1. upload  -> file saved safely -> speech-to-text or OCR -> transcript saved
                request.status = "transcript_review"
  2. process -> the user's (possibly edited) text goes through the same parser
                as typed orders -> draft -> request.status = "review_required"
"""

import hashlib
import uuid
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.models import InputAsset, OrderRequest, Transcript
from app.repositories.catalogue import load_entries
from app.services.extraction.normalizer import normalize_text
from app.services.ocr.base import OCRError
from app.services.ocr.postcorrect import correct_text
from app.services.ocr_service import ocr_vocabulary
from app.services.speech.base import SpeechError

# Allowed files. We check the first bytes of the file ("magic numbers"), not just
# the name, so a renamed .exe can't sneak in.
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
AUDIO_TYPES = {
    "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav",
    "audio/wave": ".wav", "audio/ogg": ".ogg", "audio/opus": ".opus", "audio/webm": ".webm",
    "video/webm": ".webm", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/aac": ".aac",
    "video/mp4": ".m4a",
}


def sniff(data: bytes) -> str | None:
    """Detect the real file type from its first bytes."""
    head = data[:16]
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "audio/wav"
    if head.startswith(b"ID3") or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    if head[:2] in (b"\xff\xf1", b"\xff\xf9"):
        return "audio/aac"
    if head.startswith(b"OggS"):
        return "audio/ogg"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm"
    if head[4:8] == b"ftyp":
        return "audio/mp4"
    return None


@lru_cache
def _speech_provider(size: str, device: str, compute: str, root: str, max_seconds: int):
    from app.services.speech.whisper import FasterWhisperProvider

    return FasterWhisperProvider(size, device, compute, root or None, max_seconds)


@lru_cache
def _ocr_provider(name: str, trocr_model: str, urdu_model: str = ""):
    if name == "rapidocr":
        from app.services.ocr.rapid import RapidOCRProvider

        return RapidOCRProvider()
    if name == "trocr":
        from app.services.ocr.trocr import TrOCRProvider

        return TrOCRProvider(trocr_model)
    if name == "urdu":
        from app.services.ocr.urdu import UrduHandwritingProvider

        return UrduHandwritingProvider(urdu_model)
    raise AppError("CONFIG_ERROR", f"Unknown OCR_PROVIDER '{name}'.", 500)


def get_speech_provider(settings: Settings):
    return _speech_provider(settings.whisper_model_size, settings.whisper_device,
                            settings.whisper_compute_type, settings.whisper_download_root,
                            settings.max_audio_seconds)


def get_ocr_provider(settings: Settings):
    return _ocr_provider(settings.ocr_provider, settings.trocr_model, settings.urdu_ocr_model)


def _store(settings: Settings, data: bytes, suffix: str) -> str:
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    key = f"{uuid.uuid4().hex}{suffix}"  # never use the user's file name on disk
    (folder / key).write_bytes(data)
    return key


def upload_and_transcribe(
    db: Session,
    settings: Settings,
    input_type: str,
    data: bytes,
    filename: str | None,
    language_hint: str | None,
    speech=None,
    ocr=None,
) -> OrderRequest:
    if input_type not in ("voice", "image"):
        raise AppError("VALIDATION_ERROR", "input_type must be 'voice' or 'image'.", 422)
    if not data:
        raise AppError("VALIDATION_ERROR", "The file is empty.", 422)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE", f"Files can be at most {settings.max_upload_mb} MB.", 413)

    mime = sniff(data)
    allowed = IMAGE_TYPES if input_type == "image" else AUDIO_TYPES
    if mime not in allowed:
        what = "a photo (JPG, PNG or WEBP)" if input_type == "image" else "an audio file (MP3, M4A, OGG/OPUS, WEBM, WAV)"
        raise AppError("UNSUPPORTED_FILE", f"Please upload {what}.", 415)

    request = OrderRequest(
        owner_id=settings.demo_user_id, input_type=input_type, status="processing",
        language_hint=language_hint, source="web",
    )
    db.add(request)
    db.flush()
    key = _store(settings, data, allowed[mime])
    db.add(InputAsset(
        request_id=request.id, kind="audio" if input_type == "voice" else "image", storage_key=key,
        original_filename=(filename or "")[:300] or None, mime_type=mime, size_bytes=len(data),
        checksum_sha256=hashlib.sha256(data).hexdigest(),
    ))
    db.commit()

    path = Path(settings.upload_dir) / key
    try:
        if input_type == "voice":
            provider = speech or get_speech_provider(settings)
            result = provider.transcribe(str(path), language_hint)
            transcript = Transcript(
                request_id=request.id, source_type="speech", raw_text=result.text,
                corrected_text=result.text, provider=result.provider, model=result.model,
                language=result.language, confidence=result.confidence,
                duration_ms=int(result.duration_seconds * 1000),
                metadata_json={"segments": result.segments},
            )
        else:
            provider = ocr or get_ocr_provider(settings)
            result = provider.read(data)
            vocab = ocr_vocabulary(load_entries(db))
            transcript = Transcript(
                request_id=request.id, source_type="ocr", raw_text=result.text,
                corrected_text=correct_text(result.text, vocab), provider=result.provider,
                model=result.model, language=None, confidence=result.confidence,
                metadata_json={**result.metadata,
                               "lines": [{"text": ln.text, "confidence": ln.confidence} for ln in result.lines]},
            )
    except (SpeechError, OCRError) as exc:
        request.status = "failed"
        request.error_code = exc.code
        db.commit()
        raise AppError(exc.code, exc.message, 422) from exc

    db.add(transcript)
    request.status = "transcript_review"
    db.commit()
    db.refresh(request)
    return request


def latest_transcript(request: OrderRequest) -> Transcript | None:
    return request.transcripts[-1] if request.transcripts else None


def mark_text_confirmed(request: OrderRequest, text: str) -> None:
    """Store the text the user approved; it becomes the source for the draft."""
    request.raw_text = text
    request.normalized_text = normalize_text(text)


def transcript_dict(t: Transcript | None) -> dict | None:
    if t is None:
        return None
    return {
        "id": t.id, "source_type": t.source_type, "raw_text": t.raw_text,
        "suggested_text": t.corrected_text or t.raw_text, "provider": t.provider, "model": t.model,
        "language": t.language, "confidence": t.confidence,
        "duration_seconds": (t.duration_ms or 0) / 1000 if t.duration_ms else None,
        "created_at": t.created_at,
    }


