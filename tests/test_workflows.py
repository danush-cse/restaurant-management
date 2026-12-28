import io

import pytest
from PIL import Image


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "restaurant.db"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    from app import create_app

    application = create_app()
    application.config["TESTING"] = True
    with application.test_client() as test_client:
        yield test_client


def auth(client, username="owner", password="owner123"):
    client.get("/login")
    with client.session_transaction() as sess:
        token = sess["csrf_token"]
    response = client.post(
        "/login",
        json={"username": username, "password": password},
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200, response.get_json()
    with client.session_transaction() as sess:
        token = sess["csrf_token"]
    return {"X-CSRF-Token": token}


def idli(client, headers):
    items = client.get("/api/menu-items", headers=headers).get_json()["items"]
    return next(item for item in items if item["name"] == "Idli")


def ist_today():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()


def test_login_logout_and_csrf(client):
    response = client.post("/login", json={"username": "owner", "password": "owner123"})
    assert response.status_code == 400
    headers = auth(client)
    assert client.get("/api/dashboard", headers=headers).status_code == 200
    bad = client.post("/login", json={"username": "owner", "password": "wrong"}, headers=headers)
    assert bad.status_code == 401
    assert client.post("/logout", headers=headers).status_code == 200
    assert client.get("/api/dashboard").status_code == 401


def test_fresh_database_has_menu_and_no_bills(client):
    headers = auth(client)
    categories = client.get("/api/categories", headers=headers).get_json()["categories"]
    assert {row["name"] for row in categories} >= {"Breakfast", "Lunch", "Dinner", "Snacks", "Beverages", "Others"}
    assert client.get("/api/bills", headers=headers).get_json()["bills"] == []
    dashboard = client.get("/api/dashboard", headers=headers).get_json()
    assert dashboard["today_sales_paise"] == 0
    assert dashboard["cash_paise"] == 0
    assert dashboard["upi_paise"] == 0


def test_menu_crud_and_validation(client):
    headers = auth(client)
    created = client.post("/api/categories", json={"name": "Sweets"}, headers=headers)
    assert created.status_code == 201
    category_id = created.get_json()["category"]["id"]
    assert client.post("/api/categories", json={"name": "sweets"}, headers=headers).status_code == 400
    bad_price = client.post(
        "/api/menu-items",
        json={"name": "Bad", "price": -5, "category_id": category_id, "is_available": True},
        headers=headers,
    )
    assert bad_price.status_code == 400
    image = io.BytesIO()
    Image.new("RGB", (8, 8), "orange").save(image, format="PNG")
    image.seek(0)
    saved = client.post(
        "/api/menu-items",
        data={
            "name": "Laddu",
            "price": "30",
            "category_id": str(category_id),
            "is_available": "1",
            "image": (image, "laddu.png"),
        },
        headers=headers,
        content_type="multipart/form-data",
    )
    assert saved.status_code == 201
    item = saved.get_json()["item"]
    assert item["price_paise"] == 3000
    assert item["image_url"].startswith("/static/uploads/menu/")
    updated = client.put(
        f"/api/menu-items/{item['id']}",
        json={"name": "Besan Laddu", "price": "35.50", "category_id": category_id, "is_available": False},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()["item"]["price_paise"] == 3550
    assert updated.get_json()["item"]["is_available"] is False
    blocked = client.delete(f"/api/categories/{category_id}", headers=headers)
    assert blocked.status_code == 400
    assert client.delete(f"/api/menu-items/{item['id']}", headers=headers).status_code == 200
    assert client.delete(f"/api/categories/{category_id}", headers=headers).status_code == 200


def test_cash_bill_discount_snapshot_and_cancel(client):
    headers = auth(client)
    item = idli(client, headers)
    bill_response = client.post(
        "/api/bills",
        json={
            "client_request_id": "cash-bill-001",
            "customer_name": "Ravi",
            "payment_method": "cash",
            "discount_type": "percent",
            "discount_value": 10,
            "items": [{"menu_item_id": item["id"], "quantity": 2}],
        },
        headers=headers,
    )
    assert bill_response.status_code == 201
    bill = bill_response.get_json()["bill"]
    assert bill["subtotal_paise"] == 8000
    assert bill["discount_paise"] == 800
    assert bill["gst_paise"] == 360
    assert bill["total_paise"] == 7560
    assert bill["status"] == "pending"
    short = client.post(
        f"/api/bills/{bill['id']}/payments/confirm",
        json={"amount_received": "10"},
        headers=headers,
    )
    assert short.status_code == 400
    dashboard = client.get("/api/dashboard", headers=headers).get_json()
    assert dashboard["today_sales_paise"] == 0
    paid = client.post(
        f"/api/bills/{bill['id']}/payments/confirm",
        json={"amount_received": "100"},
        headers=headers,
    )
    assert paid.status_code == 200
    saved = paid.get_json()["bill"]
    assert saved["status"] == "paid"
    assert saved["payment"]["change_paise"] == 2440
    again = client.post(
        f"/api/bills/{bill['id']}/payments/confirm",
        json={"amount_received": "100"},
        headers=headers,
    )
    assert again.status_code == 200
    assert again.get_json()["already_confirmed"] is True
    client.put(
        f"/api/menu-items/{item['id']}",
        json={
            "name": "Idli",
            "price": "99",
            "category_id": item["category_id"],
            "is_available": True,
        },
        headers=headers,
    )
    detail = client.get(f"/api/bills/{bill['id']}", headers=headers).get_json()["bill"]
    assert detail["items"][0]["unit_price_paise"] == 4000
    assert detail["items"][0]["item_name"] == "Idli"
    dashboard = client.get("/api/dashboard", headers=headers).get_json()
    assert dashboard["today_sales_paise"] == 7560
    assert dashboard["cash_paise"] == 7560
    assert dashboard["upi_paise"] == 0
    cancelled = client.post(f"/api/bills/{bill['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.get_json()["bill"]["status"] == "cancelled"
    assert client.get(f"/api/bills/{bill['id']}", headers=headers).status_code == 200
    assert client.get("/api/dashboard", headers=headers).get_json()["today_sales_paise"] == 0


def test_duplicate_request_upi_and_reports(client, tmp_path, monkeypatch):
    headers = auth(client)
    item = idli(client, headers)
    body = {
        "client_request_id": "upi-bill-001",
        "payment_method": "upi",
        "discount_type": "none",
        "items": [{"menu_item_id": item["id"], "quantity": 1}],
    }
    first = client.post("/api/bills", json=body, headers=headers).get_json()
    second = client.post("/api/bills", json=body, headers=headers).get_json()
    assert first["bill"]["id"] == second["bill"]["id"]
    assert second["created"] is False
    assert len(client.get("/api/bills", headers=headers).get_json()["bills"]) == 1
    assert client.get("/api/dashboard", headers=headers).get_json()["today_sales_paise"] == 0
    assert client.get("/api/dashboard", headers=headers).get_json()["pending_paise"] == first["bill"]["total_paise"]
    qr = client.get(f"/api/bills/{first['bill']['id']}/qr", headers=headers)
    assert qr.status_code == 200
    assert qr.mimetype == "image/png"
    assert client.get("/api/dashboard", headers=headers).get_json()["today_sales_paise"] == 0
    confirmed = client.post(f"/api/bills/{first['bill']['id']}/payments/confirm", json={}, headers=headers)
    assert confirmed.status_code == 200
    assert confirmed.get_json()["bill"]["payment"]["method"] == "upi"
    repeat = client.post(f"/api/bills/{first['bill']['id']}/payments/confirm", json={}, headers=headers)
    assert repeat.get_json()["already_confirmed"] is True
    dashboard = client.get("/api/dashboard", headers=headers).get_json()
    assert dashboard["upi_paise"] == 4200
    assert dashboard["cash_paise"] == 0
    assert dashboard["pending_paise"] == 0
    today = ist_today()
    report = client.get(f"/api/reports?from={today}&to={today}", headers=headers).get_json()
    assert report["paid_count"] == 1
    assert report["total_sales_paise"] == 4200
    assert report["tax_paise"] == 200
    exported = client.get(f"/api/reports/export.csv?from={today}&to={today}&kind=bills", headers=headers)
    assert first["bill"]["bill_number"] in exported.get_data(as_text=True)
    unavailable = client.put(
        f"/api/menu-items/{item['id']}",
        json={"name": "Idli", "price": "40", "category_id": item["category_id"], "is_available": False},
        headers=headers,
    )
    assert unavailable.status_code == 200
    rejected = client.post(
        "/api/bills",
        json={
            "client_request_id": "upi-bill-002",
            "payment_method": "cash",
            "items": [{"menu_item_id": item["id"], "quantity": 0}],
        },
        headers=headers,
    )
    assert rejected.status_code == 400
    rejected_qty = client.post(
        "/api/bills",
        json={
            "client_request_id": "upi-bill-003",
            "payment_method": "cash",
            "items": [{"menu_item_id": item["id"], "quantity": 1}],
        },
        headers=headers,
    )
    assert rejected_qty.status_code == 400

    from app import create_app

    restarted = create_app()
    restarted.config["TESTING"] = True
    with restarted.test_client() as again_client:
        restarted_headers = auth(again_client)
        bills = again_client.get("/api/bills", headers=restarted_headers).get_json()["bills"]
        assert bills[0]["bill_number"] == first["bill"]["bill_number"]


def test_settings_and_password(client):
    headers = auth(client)
    saved = client.put(
        "/api/settings",
        json={
            "restaurant_name": "Spice House",
            "address": "MG Road",
            "phone": "9988776655",
            "upi_id": "spice@okicici",
            "paper_size": "58mm",
            "currency": "INR",
            "gst_enabled": False,
            "gst_percent": 0,
            "receipt_footer": "Come again",
        },
        headers=headers,
    )
    assert saved.status_code == 200
    settings = client.get("/api/settings", headers=headers).get_json()["settings"]
    assert settings["restaurant_name"] == "Spice House"
    assert settings["paper_size"] == "58mm"
    assert settings["gst_enabled"] is False
    item = idli(client, headers)
    bill = client.post(
        "/api/bills",
        json={
            "client_request_id": "no-gst-001",
            "payment_method": "cash",
            "items": [{"menu_item_id": item["id"], "quantity": 1}],
        },
        headers=headers,
    ).get_json()["bill"]
    assert bill["gst_paise"] == 0
    assert bill["total_paise"] == 4000
    changed = client.post(
        "/api/settings/password",
        json={"current_password": "owner123", "new_password": "newpass1"},
        headers=headers,
    )
    assert changed.status_code == 200
    client.post("/logout", headers=headers)
    failed = auth(client, password="owner123") if False else None
    client.get("/login")
    with client.session_transaction() as sess:
        token = sess["csrf_token"]
    old = client.post(
        "/login",
        json={"username": "owner", "password": "owner123"},
        headers={"X-CSRF-Token": token},
    )
    assert old.status_code == 401
    auth(client, password="newpass1")


def test_staff_can_bill_but_not_admin_actions(client):
    staff = auth(client, "staff", "staff123")
    assert client.get("/dashboard", headers=staff).status_code == 200
    assert client.get("/billing", headers=staff).status_code == 200
    assert client.get("/api/dashboard", headers=staff).status_code == 200
    assert client.get("/reports", headers=staff).status_code == 302
    assert client.get("/api/reports", headers=staff).status_code == 403
    assert client.get("/api/settings", headers=staff).status_code == 403
    assert client.put(
        "/api/settings",
        json={"restaurant_name": "Nope"},
        headers=staff,
    ).status_code == 403
    assert client.post("/api/categories", json={"name": "Staff Category"}, headers=staff).status_code == 403
    item = idli(client, staff)
    assert client.put(
        f"/api/menu-items/{item['id']}",
        json={"name": "Idli", "price": "50", "category_id": item["category_id"], "is_available": True},
        headers=staff,
    ).status_code == 403
    bill = client.post(
        "/api/bills",
        json={
            "client_request_id": "staff-cash-001",
            "payment_method": "cash",
            "items": [{"menu_item_id": item["id"], "quantity": 1}],
        },
        headers=staff,
    )
    assert bill.status_code == 201
    bill_id = bill.get_json()["bill"]["id"]
    pending = client.post(
        "/api/bills",
        json={
            "client_request_id": "staff-pending-001",
            "payment_method": "upi",
            "items": [{"menu_item_id": item["id"], "quantity": 1}],
        },
        headers=staff,
    )
    assert pending.status_code == 201
    pending_id = pending.get_json()["bill"]["id"]
    assert client.post(f"/api/bills/{pending_id}/cancel", headers=staff).status_code == 200
    paid = client.post(
        f"/api/bills/{bill_id}/payments/confirm",
        json={"amount_received": "50"},
        headers=staff,
    )
    assert paid.status_code == 200
    assert paid.get_json()["bill"]["status"] == "paid"
    assert client.post(f"/api/bills/{bill_id}/cancel", headers=staff).status_code == 403
    changed = client.post(
        "/api/settings/password",
        json={"current_password": "staff123", "new_password": "staff456"},
        headers=staff,
    )
    assert changed.status_code == 200
    owner = auth(client)
    assert client.post(f"/api/bills/{bill_id}/cancel", headers=owner).status_code == 200
