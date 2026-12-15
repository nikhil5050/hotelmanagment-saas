from tests.conftest import make_menu, make_table

API = "/api/v1"


def items(p, q=1, notes=None):
    d = {"product_id": p["id"], "quantity": q}
    if notes:
        d["notes"] = notes
    return d


def test_categories_and_products_crud(client, owner_a):
    cat, prod = make_menu(client, owner_a, "120.50")
    assert prod["price"] == "120.50" and prod["is_available"]
    r = client.put(f"{API}/products/{prod['id']}", headers=owner_a, json={"category_id": cat["id"], "name": "Paneer Tikka", "price": "150"})
    assert r.json()["name"] == "Paneer Tikka" and r.json()["price"] == "150.00"
    assert client.get(f"{API}/products?q=tikka", headers=owner_a).json()["total"] == 1
    assert client.get(f"{API}/products?q=zzz", headers=owner_a).json()["total"] == 0
    assert client.get(f"{API}/products?category_id={cat['id']}", headers=owner_a).json()["total"] == 1
    # category with products can't be deleted
    assert client.delete(f"{API}/categories/{cat['id']}", headers=owner_a).status_code == 409
    assert client.delete(f"{API}/products/{prod['id']}", headers=owner_a).status_code == 200
    assert client.get(f"{API}/products", headers=owner_a).json()["total"] == 0
    assert client.delete(f"{API}/categories/{cat['id']}", headers=owner_a).status_code == 200
    assert client.get(f"{API}/categories", headers=owner_a).json() == []


def test_product_validation(client, owner_a):
    cat, _ = make_menu(client, owner_a)
    assert client.post(f"{API}/products", headers=owner_a, json={"category_id": cat["id"], "name": "Bad", "price": "-5"}).status_code == 422
    assert client.post(f"{API}/products", headers=owner_a, json={"category_id": cat["id"], "name": "", "price": "5"}).status_code == 422


def test_duplicate_table_numbers_blocked(client, owner_a):
    make_table(client, owner_a, "5")
    assert client.post(f"{API}/tables", headers=owner_a, json={"table_number": "5", "capacity": 2}).status_code == 409
    t2 = make_table(client, owner_a, "6")
    assert client.put(f"{API}/tables/{t2['id']}", headers=owner_a, json={"table_number": "5"}).status_code == 409


def test_table_status_is_derived_from_orders(client, owner_a):
    _, p = make_menu(client, owner_a)
    t = make_table(client, owner_a)
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "available"
    o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p, 2)]}).json()
    row = client.get(f"{API}/tables", headers=owner_a).json()[0]
    assert row["status"] == "occupied" and row["active_order_id"] == o["id"] and row["active_order_total"] == "200.00"
    assert client.get(f"{API}/tables/{t['id']}/current-order", headers=owner_a).json()["id"] == o["id"]
    client.post(f"{API}/orders/{o['id']}/request-bill", headers=owner_a)
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "bill_pending"
    # can't deactivate a table in use
    assert client.delete(f"{API}/tables/{t['id']}", headers=owner_a).status_code == 400
    client.post(f"{API}/bills/finalize", headers=owner_a, json={"order_id": o["id"], "payment_method": "upi", "idempotency_key": "idem-key-1"})
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "available"
    assert client.get(f"{API}/tables/{t['id']}/current-order", headers=owner_a).json() is None


def test_one_active_order_per_table_and_additional_items(client, owner_a):
    _, p = make_menu(client, owner_a, "100")
    t = make_table(client, owner_a)
    o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p, 2)]})
    assert o.status_code == 201 and o.json()["order_number"] == 1 and o.json()["subtotal"] == "200.00"
    dup = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p, 1)]})
    assert dup.status_code == 409
    oid = o.json()["id"]
    added = client.post(f"{API}/orders/{oid}/items", headers=owner_a, json={"items": [items(p, 1, "no onion")]}).json()
    assert added["id"] == oid and added["subtotal"] == "300.00" and len(added["items"]) == 2
    assert client.get(f"{API}/orders?active_only=true", headers=owner_a).json()["total"] == 1


def test_update_remove_items_and_audit_trail(client, owner_a, db):
    from app.models import AuditLog
    _, p = make_menu(client, owner_a, "50")
    t = make_table(client, owner_a)
    o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p, 2), items(p, 1, "spicy")]}).json()
    i1, i2 = o["items"]
    o = client.patch(f"{API}/orders/{o['id']}/items/{i1['id']}", headers=owner_a, json={"quantity": 4}).json()
    assert o["subtotal"] == "250.00"
    o = client.delete(f"{API}/orders/{o['id']}/items/{i2['id']}", headers=owner_a).json()
    assert o["subtotal"] == "200.00"
    assert [i["is_cancelled"] for i in o["items"]] == [False, True]
    # can't remove the last remaining item
    assert client.delete(f"{API}/orders/{o['id']}/items/{i1['id']}", headers=owner_a).status_code == 400
    actions = {a.action for a in db.query(AuditLog).all()}
    assert {"order.created", "order.item_updated", "order.item_removed"} <= actions


def test_unavailable_product_cannot_be_ordered(client, owner_a):
    _, p = make_menu(client, owner_a)
    t = make_table(client, owner_a)
    assert client.patch(f"{API}/products/{p['id']}/availability", headers=owner_a, json={"is_available": False}).json()["is_available"] is False
    r = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p)]})
    assert r.status_code == 400
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "available"  # nothing half-created


def test_price_change_does_not_alter_existing_order(client, owner_a):
    cat, p = make_menu(client, owner_a, "100")
    t = make_table(client, owner_a)
    o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p, 2)]}).json()
    client.put(f"{API}/products/{p['id']}", headers=owner_a, json={"category_id": cat["id"], "name": "Renamed", "price": "999"})
    o2 = client.get(f"{API}/orders/{o['id']}", headers=owner_a).json()
    assert o2["subtotal"] == "200.00" and o2["items"][0]["unit_price"] == "100.00" and o2["items"][0]["product_name"] == "Paneer"
    # adding more of the (now repriced) product creates a separate line at the new price
    o3 = client.post(f"{API}/orders/{o['id']}/items", headers=owner_a, json={"items": [items(p, 1)]}).json()
    assert o3["subtotal"] == "1199.00" and len(o3["items"]) == 2


def test_cancel_order_frees_table_and_completed_cannot_be_forced(client, owner_a):
    _, p = make_menu(client, owner_a)
    t = make_table(client, owner_a)
    o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p)]}).json()
    assert client.patch(f"{API}/orders/{o['id']}/status", headers=owner_a, json={"status": "completed"}).status_code == 400
    assert client.patch(f"{API}/orders/{o['id']}/status", headers=owner_a, json={"status": "cancelled", "reason": "walked out"}).json()["status"] == "cancelled"
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "available"
    assert client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [items(p)]}).status_code == 201


def test_parcel_orders_need_no_table_and_flow_through_kitchen_and_billing(client, owner_a):
    h = owner_a
    _, prod = make_menu(client, h)
    table = make_table(client, h)
    body = {"order_type": "parcel", "customer_name": "Ravi", "customer_phone": "9999999999", "items": [items(prod, 2)]}
    p1 = client.post("/api/v1/orders", json=body, headers=h)
    p2 = client.post("/api/v1/orders", json=body, headers=h)  # several parcels can be open together
    assert p1.status_code == 201 and p2.status_code == 201, p1.text
    assert p1.json()["table_number"] == "Parcel" and p1.json()["customer_name"] == "Ravi"
    assert client.get("/api/v1/tables", headers=h).json()[0]["status"] == "available"
    # dine-in still needs a table
    assert client.post("/api/v1/orders", json={"items": [items(prod)]}, headers=h).status_code == 422
    dine = client.post("/api/v1/orders", json={"table_id": table["id"], "items": [items(prod)]}, headers=h).json()

    tk = client.get("/api/v1/kitchen/tickets", headers=h).json()
    assert len(tk) == 3 and all(x["stage"] == "new" for x in tk)
    assert {x["table_number"] for x in tk} == {"Parcel", "1"}

    oid = dine["id"]
    assert client.post(f"/api/v1/kitchen/orders/{oid}/status", json={"status": "preparing"}, headers=h).status_code == 200
    stage = {x["order_id"]: x["stage"] for x in client.get("/api/v1/kitchen/tickets", headers=h).json()}
    assert stage[oid] == "preparing"

    # more food added after cooking started becomes a NEW line (not merged into the cooking one)
    client.post(f"/api/v1/orders/{oid}/items", json={"items": [items(prod)]}, headers=h)
    order = client.get(f"/api/v1/orders/{oid}", headers=h).json()
    assert sorted(i["kitchen_status"] for i in order["items"]) == ["pending", "preparing"]

    client.post(f"/api/v1/kitchen/orders/{oid}/status", json={"status": "served"}, headers=h)
    assert oid not in {x["order_id"] for x in client.get("/api/v1/kitchen/tickets", headers=h).json()}

    # cancelling removes the ticket from the board
    pid = p1.json()["id"]
    client.patch(f"/api/v1/orders/{pid}/status", json={"status": "cancelled"}, headers=h)
    assert pid not in {x["order_id"] for x in client.get("/api/v1/kitchen/tickets", headers=h).json()}
    assert len(client.get("/api/v1/orders?order_type=parcel&active_only=true", headers=h).json()["items"]) == 1
    assert client.get("/api/v1/reports/dashboard", headers=h).status_code == 200


def test_parcel_token_and_packing_charge(client, owner_a):
    h = owner_a
    _, prod = make_menu(client, h, price="100.00")
    mk = lambda: client.post("/api/v1/orders", json={"order_type": "parcel", "items": [items(prod)]}, headers=h).json()
    a, b = mk(), mk()
    assert (a["token"], b["token"]) == ("P-1", "P-2")
    assert a["subtotal"] == "100.00" and a["kitchen_stage"] == "new"  # no packing charge configured

    r = client.put("/api/v1/restaurant/settings", json={"parcel_packing_charge": "10"}, headers=h)
    assert r.status_code == 200 and float(r.json()["parcel_packing_charge"]) == 10
    c = mk()
    assert c["token"] == "P-3" and c["subtotal"] == "110.00"
    assert [i["product_name"] for i in c["items"]] == ["Paneer", "Packing charge"]
    # packing is not a kitchen item
    ticket = next(t for t in client.get("/api/v1/kitchen/tickets", headers=h).json() if t["order_id"] == c["id"])
    assert [i["product_name"] for i in ticket["items"]] == ["Paneer"] and ticket["token"] == "P-3"
    # dine-in orders never get a token or packing charge
    tb = make_table(client, h)
    d = client.post("/api/v1/orders", json={"table_id": tb["id"], "items": [items(prod)]}, headers=h).json()
    assert d["token"] is None and d["subtotal"] == "100.00"

    client.post(f"/api/v1/kitchen/orders/{c['id']}/status", json={"status": "ready"}, headers=h)
    assert client.get(f"/api/v1/orders/{c['id']}", headers=h).json()["kitchen_stage"] == "ready"


def test_kitchen_can_be_switched_off(client, owner_a):
    from tests.conftest import make_menu, make_table
    _, p = make_menu(client, owner_a, "100", None)
    t = make_table(client, owner_a)
    body = lambda tid: {"table_id": tid, "items": [{"product_id": p["id"], "quantity": 1}]}
    o = client.post(f"{API}/orders", headers=owner_a, json=body(t["id"])).json()
    assert o["kitchen_stage"] == "new" and len(client.get(f"{API}/kitchen/tickets", headers=owner_a).json()) == 1
    assert client.put(f"{API}/restaurant/settings", headers=owner_a, json={"kitchen_enabled": False}).json()["kitchen_enabled"] is False
    assert client.get(f"{API}/kitchen/tickets", headers=owner_a).json() == []
    assert client.get(f"{API}/orders/{o['id']}", headers=owner_a).json()["kitchen_stage"] == "done"  # old tickets cleared
    t2 = make_table(client, owner_a, "T2")
    o2 = client.post(f"{API}/orders", headers=owner_a, json=body(t2["id"])).json()
    assert o2["kitchen_stage"] == "done" and client.get(f"{API}/kitchen/tickets", headers=owner_a).json() == []
