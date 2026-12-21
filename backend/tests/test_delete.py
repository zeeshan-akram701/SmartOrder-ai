"""Deleting orders: drafts and confirmed orders can be removed completely."""

import uuid

from app.core.config import get_settings
from app.models import DraftItem, InputAsset, IntegrationAttempt, OrderDraft, OrderRequest, ReviewEvent
from app.services import order_service as svc


def create(client, text):
    r = client.post("/api/v1/order-requests", json={"input_type": "text", "text": text})
    assert r.status_code == 201
    return r.json()


def test_delete_unconfirmed_draft_removes_everything(client, db_session):
    body = create(client, "2 ture cheeni aur 5 kg aata")
    request_id, draft_id = body["request"]["id"], body["draft"]["id"]

    r = client.delete(f"/api/v1/order-requests/{request_id}")
    assert r.status_code == 204

    assert client.get(f"/api/v1/drafts/{draft_id}").status_code == 404
    assert client.get(f"/api/v1/order-requests/{request_id}").status_code == 404
    assert all(o["id"] != request_id for o in client.get("/api/v1/order-requests").json())
    for model in (OrderDraft, DraftItem, ReviewEvent):
        assert db_session.query(model).count() == 0


def test_delete_confirmed_order(client, db_session):
    body = create(client, "2 ture cheeni")
    draft_id = body["draft"]["id"]
    assert client.post(f"/api/v1/drafts/{draft_id}/confirm", json={"confirmed": True}).status_code == 200
    assert db_session.query(IntegrationAttempt).count() == 1  # not_configured hand-off is recorded

    assert client.delete(f"/api/v1/order-requests/{body['request']['id']}").status_code == 204
    assert client.get(f"/api/v1/drafts/{draft_id}").status_code == 404
    assert db_session.query(IntegrationAttempt).count() == 0


def test_delete_only_removes_that_order(client):
    keep = create(client, "1 darjan anday")
    gone = create(client, "5 kg aata")
    assert client.delete(f"/api/v1/order-requests/{gone['request']['id']}").status_code == 204
    assert client.get(f"/api/v1/drafts/{keep['draft']['id']}").status_code == 200


def test_delete_unknown_order_is_404(client):
    r = client.delete(f"/api/v1/order-requests/{uuid.uuid4()}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_order_sent_to_maalhub_cannot_be_deleted(client, db_session):
    body = create(client, "2 ture cheeni")
    attempt = IntegrationAttempt(draft_id=uuid.UUID(body["draft"]["id"]), idempotency_key="k1",
                                 target="maalhub", status="succeeded")
    db_session.add(attempt)
    db_session.commit()
    r = client.delete(f"/api/v1/order-requests/{body['request']['id']}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ORDER_ALREADY_SENT"


def test_uploaded_file_is_removed_from_disk(db_session, tmp_path):
    settings = get_settings().model_copy(update={"upload_dir": str(tmp_path)})
    request = OrderRequest(owner_id=settings.demo_user_id, input_type="image", status="transcript_review")
    db_session.add(request)
    db_session.flush()
    (tmp_path / "photo.jpg").write_bytes(b"x")
    outside = tmp_path.parent / f"outside-{uuid.uuid4().hex}.jpg"
    outside.write_bytes(b"x")
    db_session.add_all([
        InputAsset(request_id=request.id, kind="image", storage_key="photo.jpg", mime_type="image/jpeg",
                   size_bytes=1, checksum_sha256="0" * 64),
        # A bad key must never reach outside the upload folder.
        InputAsset(request_id=request.id, kind="image", storage_key=f"../{outside.name}", mime_type="image/jpeg",
                   size_bytes=1, checksum_sha256="0" * 64),
    ])
    db_session.commit()

    svc.delete_request(db_session, settings, request.id)

    assert not (tmp_path / "photo.jpg").exists()
    assert outside.exists()
    assert db_session.query(InputAsset).count() == 0
    outside.unlink()
