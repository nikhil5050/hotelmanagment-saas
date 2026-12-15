import threading
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.security import utcnow
from app.main import app
from app.models import AuditLog, Bill, Order
from tests.conftest import make_menu, make_table

API = "/api/v1"


def setup_order(client, h, price="100", qty=2, gst=None):
    cat, p = make_menu(client, h, price, gst)
    t = make_table(client, h)
    o = client.post(f"{API}/orders", headers=h, json={"table_id": t["id"], "items": [{"product_id": p["id"], "quantity": qty}]}).json()
    return cat, p, t, o


def fin(client, h, order, key="idem-key-0001", method="cash", discount=None):
    body = {"order_id": order["id"], "payment_method": method, "idempotency_key": key}
    if discount:
        body["discount"] = discount
    return client.post(f"{API}/bills/finalize", headers=h, json=body)


def enable_gst(client, h, **kw):
    r = client.put(f"{API}/restaurant/settings", headers=h, json={"gst_enabled": True, "default_gst_rate": "5", **kw})
    assert r.status_code == 200, r.text


def test_preview_without_gst(client, owner_a):
    _, _, _, o = setup_order(client, owner_a)
    pv = client.post(f"{API}/bills/preview", headers=owner_a, json={"order_id": o["id"]}).json()
    assert pv["subtotal"] == "200.00" and pv["grand_total"] == "200.00" and pv["total_tax"] == "0.00"


def test_preview_with_gst_discount(client, owner_a):
    enable_gst(client, owner_a)
    _, _, _, o = setup_order(client, owner_a)
    pv = client.post(f"{API}/bills/preview", headers=owner_a, json={"order_id": o["id"], "discount": {"type": "percent", "value": "10"}}).json()
    assert (pv["subtotal"], pv["discount_amount"], pv["taxable_amount"], pv["cgst"], pv["sgst"], pv["grand_total"]) == ("200.00", "20.00", "180.00", "4.50", "4.50", "189.00")


def test_product_level_gst_overrides_default(client, owner_a):
    enable_gst(client, owner_a)
    _, _, _, o = setup_order(client, owner_a, gst="18")
    pv = client.post(f"{API}/bills/preview", headers=owner_a, json={"order_id": o["id"]}).json()
    assert pv["total_tax"] == "36.00" and pv["grand_total"] == "236.00"


def test_invalid_discount_rejected(client, owner_a):
    _, _, _, o = setup_order(client, owner_a)
    r = client.post(f"{API}/bills/preview", headers=owner_a, json={"order_id": o["id"], "discount": {"type": "amount", "value": "500"}})
    assert r.status_code == 400
    r = client.put(f"{API}/restaurant/settings", headers=owner_a, json={"max_discount_percent": "10"})
    r = client.post(f"{API}/bills/preview", headers=owner_a, json={"order_id": o["id"], "discount": {"type": "percent", "value": "50"}})
    assert r.status_code == 400


def test_finalize_completes_order_frees_table_and_records_payment(client, owner_a, db):
    _, _, t, o = setup_order(client, owner_a)
    r = fin(client, owner_a, o, method="upi")
    assert r.status_code == 201
    b = r.json()
    assert b["bill_number"] == 1 and b["payment_method"] == "upi" and b["grand_total"] == "200.00" and b["status"] == "final"
    assert b["restaurant_snapshot"]["name"] == "Restaurant A" and b["items"][0]["product_name"] == "Paneer"
    assert client.get(f"{API}/orders/{o['id']}", headers=owner_a).json()["status"] == "completed"
    assert client.get(f"{API}/tables", headers=owner_a).json()[0]["status"] == "available"
    assert len(db.query(Bill).one().payments) == 1
    # a closed order can't be edited
    assert client.post(f"{API}/orders/{o['id']}/items", headers=owner_a, json={"items": []}).status_code == 422
    assert client.delete(f"{API}/orders/{o['id']}/items/{o['items'][0]['id']}", headers=owner_a).status_code == 400


def test_idempotent_finalize_returns_same_bill(client, owner_a, db):
    _, _, _, o = setup_order(client, owner_a)
    a = fin(client, owner_a, o, key="same-key-12345")
    b = fin(client, owner_a, o, key="same-key-12345")
    assert a.status_code == 201 and b.status_code == 200 and a.json()["id"] == b.json()["id"]
    assert db.query(Bill).count() == 1


def test_second_bill_for_same_order_with_new_key_rejected(client, owner_a, db):
    _, _, _, o = setup_order(client, owner_a)
    fin(client, owner_a, o, key="key-number-1")
    r = fin(client, owner_a, o, key="key-number-2")
    assert r.status_code == 409 and db.query(Bill).count() == 1


def test_concurrent_finalize_creates_single_bill(client, owner_a, db):
    _, _, _, o = setup_order(client, owner_a)
    results = []

    def go(key):
        c = TestClient(app)
        results.append(fin(c, owner_a, o, key=key).status_code)

    ts = [threading.Thread(target=go, args=(f"concurrent-key-{i}",)) for i in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    db.expire_all()
    assert db.query(Bill).count() == 1, results
    assert results.count(201) == 1


def test_bill_snapshot_survives_menu_and_settings_changes(client, owner_a):
    enable_gst(client, owner_a)
    cat, p, _, o = setup_order(client, owner_a)
    bill = fin(client, owner_a, o).json()
    client.put(f"{API}/products/{p['id']}", headers=owner_a, json={"category_id": cat["id"], "name": "Changed", "price": "999"})
    client.put(f"{API}/restaurant/settings", headers=owner_a, json={"gst_enabled": False})
    client.put(f"{API}/restaurant", headers=owner_a, json={"name": "New Name"})
    again = client.get(f"{API}/bills/{bill['id']}", headers=owner_a).json()
    assert again["grand_total"] == bill["grand_total"] == "210.00"
    assert again["items"][0]["product_name"] == "Paneer" and again["items"][0]["unit_price"] == "100.00"
    assert again["gst_enabled"] is True and again["restaurant_snapshot"]["name"] == "Restaurant A"
    assert client.get(f"{API}/bills/{bill['id']}/print", headers=owner_a).json()["bill_number"] == 1  # reprint


def test_bill_numbers_sequential_and_search(client, owner_a):
    cat, p = make_menu(client, owner_a)
    for n in ("1", "2"):
        t = make_table(client, owner_a, n)
        o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [{"product_id": p["id"], "quantity": 1}]}).json()
        assert fin(client, owner_a, o, key=f"key-for-table-{n}").json()["bill_number"] == int(n)
    lst = client.get(f"{API}/bills", headers=owner_a).json()
    assert lst["total"] == 2 and lst["items"][0]["bill_number"] == 2
    assert client.get(f"{API}/bills?q=2", headers=owner_a).json()["total"] >= 1
    assert client.get(f"{API}/bills?payment_method=card", headers=owner_a).json()["total"] == 0
    assert client.get(f"{API}/bills?sort=oldest", headers=owner_a).json()["items"][0]["bill_number"] == 1


def test_void_bill_audited_and_requires_reason(client, owner_a, db):
    _, _, _, o = setup_order(client, owner_a)
    b = fin(client, owner_a, o).json()
    assert client.post(f"{API}/bills/{b['id']}/void", headers=owner_a, json={"reason": ""}).status_code == 422
    v = client.post(f"{API}/bills/{b['id']}/void", headers=owner_a, json={"reason": "Wrong table"})
    assert v.status_code == 200 and v.json()["status"] == "voided" and v.json()["void_reason"] == "Wrong table"
    assert client.post(f"{API}/bills/{b['id']}/void", headers=owner_a, json={"reason": "again"}).status_code == 409
    assert db.query(AuditLog).filter_by(action="bill.voided").count() == 1
    assert client.get(f"{API}/bills/{b['id']}", headers=owner_a).status_code == 200  # never deleted


def test_idempotency_key_reuse_for_other_order_rejected(client, owner_a):
    cat, p = make_menu(client, owner_a)
    t1, t2 = make_table(client, owner_a, "1"), make_table(client, owner_a, "2")
    o1 = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t1["id"], "items": [{"product_id": p["id"], "quantity": 1}]}).json()
    o2 = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t2["id"], "items": [{"product_id": p["id"], "quantity": 1}]}).json()
    fin(client, owner_a, o1, key="shared-key-123")
    assert fin(client, owner_a, o2, key="shared-key-123").status_code == 409


def test_invalid_payment_method(client, owner_a):
    _, _, _, o = setup_order(client, owner_a)
    assert fin(client, owner_a, o, method="bitcoin").status_code == 422


def split(client, h, order, payments, key="split-key-0001"):
    return client.post(f"{API}/bills/finalize", headers=h, json={"order_id": order["id"], "payments": payments, "idempotency_key": key})


def test_split_payment_cash_and_upi(client, owner_a, db):
    _, _, _, o = setup_order(client, owner_a)  # 2 x 100 = 200
    r = split(client, owner_a, o, [{"method": "cash", "amount": "120"}, {"method": "upi", "amount": "80"}])
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["payment_method"] == "split"
    assert {(p["method"], p["amount"]) for p in b["payments"]} == {("cash", "120.00"), ("upi", "80.00")}
    rep = client.get(f"{API}/reports/daily", headers=owner_a).json()
    assert rep["cash_sales"] == "120.00" and rep["upi_sales"] == "80.00" and rep["total_sales"] == "200.00"
    assert client.get(f"{API}/bills?payment_method=upi", headers=owner_a).json()["total"] == 1
    assert client.get(f"{API}/bills?payment_method=card", headers=owner_a).json()["total"] == 0


def test_split_payment_must_match_total(client, owner_a):
    _, _, _, o = setup_order(client, owner_a)
    assert split(client, owner_a, o, [{"method": "cash", "amount": "100"}, {"method": "upi", "amount": "50"}]).status_code == 400
    assert split(client, owner_a, o, [{"method": "cash", "amount": "150"}, {"method": "upi", "amount": "100"}]).status_code == 400
    assert split(client, owner_a, o, [{"method": "cash", "amount": "100"}, {"method": "cash", "amount": "100"}]).status_code == 422


def test_single_method_still_works(client, owner_a):
    _, _, _, o = setup_order(client, owner_a)
    b = fin(client, owner_a, o, method="card").json()
    assert b["payment_method"] == "card" and b["payments"] == [{"method": "card", "amount": "200.00"}]
