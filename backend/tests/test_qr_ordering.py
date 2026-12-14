from tests.conftest import make_menu, make_table, register

API = "/api/v1"


def setup(client, owner):
    _, prod = make_menu(client, owner, "100")
    table = make_table(client, owner, "7")
    return prod, table


def test_every_new_table_gets_its_own_qr_token(client, owner_a):
    t1, t2 = make_table(client, owner_a, "1"), make_table(client, owner_a, "2")
    assert len(t1["qr_token"]) >= 16 and t1["qr_token"] != t2["qr_token"]
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["qr_token"]


def test_guest_sees_menu_without_login(client, owner_a):
    prod, table = setup(client, owner_a)
    r = client.get(f"{API}/public/t/{table['qr_token']}")
    assert r.status_code == 200
    d = r.json()
    assert d["table_number"] == "7" and d["can_order"] and d["order"] is None
    assert d["categories"][0]["products"][0]["id"] == prod["id"]
    assert "gst_rate" not in d["categories"][0]["products"][0]


def test_unknown_token_404(client):
    assert client.get(f"{API}/public/t/nope").status_code == 404


def test_guest_order_then_add_more_lands_on_one_order(client, owner_a):
    prod, table = setup(client, owner_a)
    tok = table["qr_token"]
    r = client.post(f"{API}/public/t/{tok}/orders", json={"items": [{"product_id": prod["id"], "quantity": 2}], "customer_name": "Asha"})
    assert r.status_code == 201 and r.json()["subtotal"] == "200.00"
    r = client.post(f"{API}/public/t/{tok}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1, "notes": "spicy"}]})
    assert r.status_code == 201 and r.json()["subtotal"] == "300.00"
    # staff sees ONE running order on the table, marked as QR
    orders = client.get(f"{API}/orders?active_only=true", headers=owner_a).json()["items"]
    assert len(orders) == 1 and orders[0]["source"] == "qr" and orders[0]["table_number"] == "7"
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "occupied"


def test_guest_request_bill_flips_table_to_bill_pending(client, owner_a):
    prod, table = setup(client, owner_a)
    tok = table["qr_token"]
    assert client.post(f"{API}/public/t/{tok}/request-bill").status_code == 400  # nothing ordered yet
    client.post(f"{API}/public/t/{tok}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    r = client.post(f"{API}/public/t/{tok}/request-bill")
    assert r.status_code == 200 and r.json()["status"] == "bill_pending"
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "bill_pending"


def test_guest_cannot_order_other_restaurants_product(client, owner_a):
    _, table = setup(client, owner_a)
    other = register(client, "b@b.com", "Restaurant B")
    _, other_prod = make_menu(client, other, "50")
    r = client.post(f"{API}/public/t/{table['qr_token']}/orders", json={"items": [{"product_id": other_prod["id"], "quantity": 1}]})
    assert r.status_code == 404


def test_unavailable_product_rejected(client, owner_a):
    prod, table = setup(client, owner_a)
    client.patch(f"{API}/products/{prod['id']}/availability", headers=owner_a, json={"is_available": False})
    r = client.post(f"{API}/public/t/{table['qr_token']}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    assert r.status_code == 400


def test_regenerating_qr_kills_the_old_code(client, owner_a):
    _, table = setup(client, owner_a)
    new = client.post(f"{API}/tables/{table['id']}/regenerate-qr", headers=owner_a).json()["qr_token"]
    assert new != table["qr_token"]
    assert client.get(f"{API}/public/t/{table['qr_token']}").status_code == 404
    assert client.get(f"{API}/public/t/{new}").status_code == 200


def test_deactivated_table_qr_stops_working(client, owner_a):
    _, table = setup(client, owner_a)
    client.delete(f"{API}/tables/{table['id']}", headers=owner_a)
    assert client.get(f"{API}/public/t/{table['qr_token']}").status_code == 404


def test_other_owner_cannot_regenerate_my_qr(client, owner_a):
    _, table = setup(client, owner_a)
    other = register(client, "c@c.com", "Restaurant C")
    assert client.post(f"{API}/tables/{table['id']}/regenerate-qr", headers=other).status_code == 404


def test_guest_order_blocked_when_restaurant_suspended(client, owner_a, db):
    from app.models import Restaurant
    prod, table = setup(client, owner_a)
    for r in db.query(Restaurant).all():
        r.is_active = False
    db.commit()
    assert client.get(f"{API}/public/t/{table['qr_token']}").json()["can_order"] is False
    r = client.post(f"{API}/public/t/{table['qr_token']}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    assert r.status_code == 402


def test_guest_order_rate_limited(client, owner_a):
    prod, table = setup(client, owner_a)
    codes = [client.post(f"{API}/public/t/{table['qr_token']}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]}).status_code for _ in range(22)]
    assert codes[-1] == 429


def test_qr_alerts_report_only_guest_activity(client, owner_a):
    prod, table = setup(client, owner_a)
    first = client.get(f"{API}/orders/qr-alerts", headers=owner_a).json()
    assert first["events"] == []
    cur = first["cursor"]
    tok = table["qr_token"]
    client.post(f"{API}/public/t/{tok}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    client.post(f"{API}/public/t/{tok}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    client.post(f"{API}/public/t/{tok}/request-bill")
    # a staff-created order must NOT ring
    t2 = make_table(client, owner_a, "8")
    client.post(f"{API}/orders", headers=owner_a, json={"table_id": t2["id"], "items": [{"product_id": prod["id"], "quantity": 1}]})
    r = client.get(f"{API}/orders/qr-alerts", headers=owner_a, params={"since": cur}).json()
    assert [(e["kind"], e["new"], e["table"]) for e in r["events"]] == [("order", True, "7"), ("order", False, "7"), ("bill", False, "7")]
    # nothing new after the returned cursor
    assert client.get(f"{API}/orders/qr-alerts", headers=owner_a, params={"since": r["cursor"]}).json()["events"] == []


def test_qr_alerts_are_tenant_scoped(client, owner_a):
    prod, table = setup(client, owner_a)
    other = register(client, "d@d.com", "Restaurant D")
    cur = client.get(f"{API}/orders/qr-alerts", headers=other).json()["cursor"]
    client.post(f"{API}/public/t/{table['qr_token']}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    assert client.get(f"{API}/orders/qr-alerts", headers=other, params={"since": cur}).json()["events"] == []


def test_kitchen_ticket_marks_qr_orders(client, owner_a):
    prod, table = setup(client, owner_a)
    client.post(f"{API}/public/t/{table['qr_token']}/orders", json={"items": [{"product_id": prod["id"], "quantity": 1}], "customer_name": "Asha"})
    t2 = make_table(client, owner_a, "8")
    client.post(f"{API}/orders", headers=owner_a, json={"table_id": t2["id"], "items": [{"product_id": prod["id"], "quantity": 1}]})
    got = {t["table_number"]: t["source"] for t in client.get(f"{API}/kitchen/tickets", headers=owner_a).json()}
    assert got == {"7": "qr", "8": "staff"}
