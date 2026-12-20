def create(client, text):
    r = client.post("/api/v1/order-requests", json={"input_type": "text", "text": text})
    assert r.status_code == 201, r.text
    return r.json()


def item_payload(item, **changes):
    data = {k: item[k] for k in ("id", "product_id", "quantity_original", "unit_original", "rate", "note")}
    data.update(changes)
    return data


def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/ready").json()["database"] == "ok"


def test_text_to_draft_with_tura_rule(client):
    body = create(client, "2 ture cheeni aur 5 kg aata")
    assert body["request"]["status"] == "review_required"
    items = body["draft"]["items"]
    sugar, flour = items
    assert sugar["product"]["name"] == "Sugar"
    assert (sugar["quantity_original"], sugar["unit_original"], sugar["unit_raw"]) == (2, "tura", "ture")
    assert (sugar["quantity_normalized"], sugar["unit_normalized"]) == (100, "kg")
    assert sugar["raw_phrase"] == "2 ture cheeni"
    assert flour["product"]["sku"] == "FLR-001"
    assert body["draft"]["can_confirm"] is True


def test_ambiguous_line_blocks_confirm_until_user_picks(client):
    body = create(client, "1 darjan sabun")
    draft = body["draft"]
    line = draft["items"][0]
    assert line["product_id"] is None
    assert {c["name"] for c in line["candidates"]} >= {"Bath Soap", "Laundry Soap Bar"}
    assert line["warnings"][0]["code"] == "product_match_required"
    assert draft["can_confirm"] is False

    r = client.post(f"/api/v1/drafts/{draft['id']}/confirm", json={"confirmed": True})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    choice = line["candidates"][0]["product_id"]
    r = client.patch(f"/api/v1/drafts/{draft['id']}",
                     json={"version": 1, "items": [item_payload(line, product_id=choice)]})
    assert r.status_code == 200, r.text
    edited = r.json()
    assert edited["version"] == 2
    assert edited["items"][0]["match_status"] == "user_selected"
    assert edited["items"][0]["product"]["id"] == choice
    assert edited["items"][0]["quantity_normalized"] == 12  # 1 darjan = 12 piece
    assert edited["can_confirm"] is True


def test_edit_add_remove_and_confirm_is_idempotent(client):
    draft = create(client, "2 ture cheeni, 3 kg besan")["draft"]
    sugar = draft["items"][0]
    products = client.get("/api/v1/catalogue/products", params={"q": "ghee"}).json()
    ghee = products[0]
    payload = {
        "version": draft["version"],
        "customer_name": "Bismillah Store",
        "items": [
            item_payload(sugar, rate=7000),  # keep sugar, add a rate per tura
            {"product_id": ghee["id"], "quantity_original": 1, "unit_original": "peti", "rate": 6000},
        ],  # besan removed
    }
    r = client.patch(f"/api/v1/drafts/{draft['id']}", json=payload)
    assert r.status_code == 200, r.text
    edited = r.json()
    assert len(edited["items"]) == 2
    assert edited["items"][1]["source"] == "user"
    assert edited["items"][1]["quantity_normalized"] == 12  # 1 peti ghee = 12 packets
    assert edited["total_amount"] == 2 * 7000 + 6000

    r1 = client.post(f"/api/v1/drafts/{draft['id']}/confirm", json={"confirmed": True})
    assert r1.status_code == 200, r1.text
    confirmed = r1.json()
    assert confirmed["status"] == "confirmed"
    assert confirmed["integration"]["status"] == "not_configured"

    r2 = client.post(f"/api/v1/drafts/{draft['id']}/confirm", json={"confirmed": True})
    assert r2.status_code == 200
    assert r2.json()["confirmed_at"] == confirmed["confirmed_at"]

    # Confirmed orders cannot be edited any more
    r3 = client.patch(f"/api/v1/drafts/{draft['id']}", json={"items": []})
    assert r3.status_code == 409


def test_confirm_requires_explicit_true(client):
    draft = create(client, "2 kg cheeni")["draft"]
    r = client.post(f"/api/v1/drafts/{draft['id']}/confirm", json={"confirmed": False})
    assert r.status_code == 422


def test_version_conflict(client):
    draft = create(client, "2 kg cheeni")["draft"]
    r = client.patch(f"/api/v1/drafts/{draft['id']}", json={"version": 99, "items": []})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "VERSION_CONFLICT"


def test_empty_text_rejected_and_unknown_id_404(client):
    r = client.post("/api/v1/order-requests", json={"text": "   "})
    assert r.status_code == 422
    r = client.get("/api/v1/drafts/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_recent_requests_listed(client):
    create(client, "2 kg cheeni")
    rows = client.get("/api/v1/order-requests").json()
    assert rows[0]["item_count"] == 1
    assert rows[0]["order_number"].startswith("SO-")


def test_tura_is_50_kg_for_every_product(client):
    items = create(client, "5 tura atta, 3 tura kaly chaany")["draft"]["items"]
    assert [(i["product"]["sku"], i["quantity_normalized"], i["unit_normalized"]) for i in items] == [
        ("FLR-001", 250, "kg"), ("PUL-006", 150, "kg")]
