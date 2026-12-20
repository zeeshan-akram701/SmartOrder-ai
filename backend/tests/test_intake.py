"""Voice / photo upload flow, with fake speech and OCR engines (fast, no models)."""

import pytest

from app.core.config import Settings, get_settings
from app.services import intake_service
from app.services.ocr.base import OCRError, OCRLine, OCRResult
from app.services.speech.base import SpeechError, SpeechResult

MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 100
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 100


class FakeSpeech:
    name = "fake"
    text = "دو توڑے چینی اور پانچ کلو آٹا"
    error = None

    def transcribe(self, path, language=None):
        if self.error:
            raise SpeechError(*self.error)
        return SpeechResult(text=self.text, language="ur", duration_seconds=3.2, confidence=0.9,
                            provider="fake", model="fake-1")


class FakeOCR:
    name = "fake"

    def read(self, data):
        if data.endswith(b"BAD"):
            raise OCRError("NO_TEXT_FOUND", "No writing could be read in this photo.")
        return OCRResult(text="a kilo cheeni\nBismillah Traders", lines=[OCRLine("a kilo cheeni", 0.8)],
                         confidence=0.8, provider="fake")


@pytest.fixture()
def intake_client(client, tmp_path, monkeypatch):
    settings = Settings(upload_dir=str(tmp_path), max_upload_mb=1, seed_on_startup=False)
    client.app.dependency_overrides[get_settings] = lambda: settings
    speech = FakeSpeech()
    monkeypatch.setattr(intake_service, "get_speech_provider", lambda s: speech)
    monkeypatch.setattr(intake_service, "get_ocr_provider", lambda s: FakeOCR())
    client.speech = speech
    client.tmp = tmp_path
    return client


def upload(client, kind, data, name="x"):
    return client.post("/api/v1/order-requests/upload", data={"input_type": kind},
                       files={"file": (name, data, "application/octet-stream")})


def test_voice_upload_then_process(intake_client):
    r = upload(intake_client, "voice", MP3, "note.mp3")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["request"]["status"] == "transcript_review"
    assert body["transcript"]["source_type"] == "speech"
    assert body["transcript"]["suggested_text"] == FakeSpeech.text
    assert len(list(intake_client.tmp.iterdir())) == 1  # stored with a generated name
    assert not (intake_client.tmp / "note.mp3").exists()

    rid = body["request"]["id"]
    r = intake_client.post(f"/api/v1/order-requests/{rid}/process", json={"text": "2 ture cheeni, 5 kg aata"})
    assert r.status_code == 200, r.text
    draft = r.json()["draft"]
    assert draft["input_type"] == "voice"
    assert [i["product"]["sku"] for i in draft["items"]] == ["SUG-001", "FLR-001"]
    assert draft["items"][0]["quantity_normalized"] == 100
    assert draft["source_text"] == "2 ture cheeni, 5 kg aata"  # the text the user approved

    r = intake_client.post(f"/api/v1/order-requests/{rid}/process", json={"text": "1 kg cheeni"})
    assert r.status_code == 409


def test_photo_upload_is_corrected_and_headings_skipped(intake_client):
    r = upload(intake_client, "image", JPG, "list.jpg")
    assert r.status_code == 201, r.text
    t = r.json()["transcript"]
    assert t["raw_text"] == "a kilo cheeni\nBismillah Traders"
    assert t["suggested_text"].startswith("2 kilo cheeni")
    rid = r.json()["request"]["id"]
    draft = intake_client.post(f"/api/v1/order-requests/{rid}/process", json={"text": t["suggested_text"]}).json()["draft"]
    assert len(draft["items"]) == 1
    assert draft["ignored_phrases"] == ["bismillah traders"]


def test_wrong_file_type_and_size_rejected(intake_client):
    r = upload(intake_client, "voice", JPG)
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "UNSUPPORTED_FILE"
    r = upload(intake_client, "image", b"MZ\x90\x00 not an image")
    assert r.status_code == 415
    r = upload(intake_client, "image", JPG + b"\x00" * (1024 * 1024 + 10))
    assert r.status_code == 413


def test_model_failure_is_a_clear_error(intake_client):
    intake_client.speech.error = ("NO_SPEECH", "No speech was heard in this recording.")
    r = upload(intake_client, "voice", MP3)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "NO_SPEECH"
    r = upload(intake_client, "image", JPG + b"BAD")
    assert r.json()["error"]["code"] == "NO_TEXT_FOUND"
    rows = intake_client.get("/api/v1/order-requests").json()
    assert rows[0]["status"] == "failed"


def test_process_needs_a_transcript(intake_client):
    rid = intake_client.post("/api/v1/order-requests", json={"text": "2 kg cheeni"}).json()["request"]["id"]
    r = intake_client.post(f"/api/v1/order-requests/{rid}/process", json={"text": "x"})
    assert r.status_code == 409


def test_uploaded_file_can_be_viewed(intake_client):
    rid = upload(intake_client, "image", JPG).json()["request"]["id"]
    r = intake_client.get(f"/api/v1/order-requests/{rid}/asset")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.content == JPG
