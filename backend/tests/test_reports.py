from datetime import timedelta
from zoneinfo import ZoneInfo

from app.core.security import utcnow
from app.models import Bill
from tests.conftest import make_menu, make_table

API = "/api/v1"


def sale(client, h, p, table, method="cash", qty=1, key=None, discount=None):
    o = client.post(f"{API}/orders", headers=h, json={"table_id": table["id"], "items": [{"product_id": p["id"], "quantity": qty}]}).json()
    body = {"order_id": o["id"], "payment_method": method, "idempotency_key": key or f"k-{o['id']}"}
    if discount:
        body["discount"] = discount
    r = client.post(f"{API}/bills/finalize", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_reports_totals_methods_and_void_policy(client, owner_a):
    _, p = make_menu(client, owner_a, "100")
    t = make_table(client, owner_a)
    sale(client, owner_a, p, t, "cash", 1)
    sale(client, owner_a, p, t, "upi", 2, discount={"type": "amount", "value": "20"})
    b3 = sale(client, owner_a, p, t, "card", 3)
    client.post(f"{API}/bills/{b3['id']}/void", headers=owner_a, json={"reason": "mistake"})

    d = client.get(f"{API}/reports/daily", headers=owner_a).json()
    assert d["bill_count"] == 2 and d["total_sales"] == "280.00"       # 100 + (200-20); voided excluded
    assert (d["cash_sales"], d["upi_sales"], d["card_sales"]) == ("100.00", "180.00", "0.00")
    assert d["total_discounts"] == "20.00" and d["average_bill_value"] == "140.00"
    assert d["voided_count"] == 1 and d["voided_total"] == "300.00"
    assert d["top_products"][0] == {"name": "Paneer", "quantity": 3, "revenue": "300.00"}
    assert len(d["sales_by_day"]) == 1 and d["sales_by_day"][0]["total"] == "280.00"

    for ep in ("weekly", "monthly"):
        assert client.get(f"{API}/reports/{ep}", headers=owner_a).json()["total_sales"] == "280.00"
    assert client.get(f"{API}/reports/payment-methods", headers=owner_a).json()[1] == {"method": "upi", "count": 1, "total": "180.00"}
    assert client.get(f"{API}/reports/top-products", headers=owner_a).json()[0]["quantity"] == 3


def test_dashboard_uses_live_data(client, owner_a):
    _, p = make_menu(client, owner_a, "100")
    t1, t2 = make_table(client, owner_a, "1"), make_table(client, owner_a, "2")
    sale(client, owner_a, p, t1)
    client.post(f"{API}/orders", headers=owner_a, json={"table_id": t2["id"], "items": [{"product_id": p["id"], "quantity": 1}]})
    d = client.get(f"{API}/reports/dashboard?preset=today", headers=owner_a).json()
    assert d["cards"]["sales"] == "100.00" and d["cards"]["bills"] == 1 and d["cards"]["orders"] == 2
    assert d["cards"]["active_tables"] == 1 and d["table_occupancy"] == {"total": 2, "occupied": 1, "bill_pending": 0, "available": 1}
    assert len(d["recent_bills"]) == 1 and len(d["recent_orders"]) == 2
    empty = client.get(f"{API}/reports/dashboard?preset=yesterday", headers=owner_a).json()
    assert empty["cards"]["sales"] == "0.00" and empty["cards"]["bills"] == 0


def test_date_filters_and_restaurant_timezone(client, owner_a, db):
    _, p = make_menu(client, owner_a, "100")
    t = make_table(client, owner_a)
    b = sale(client, owner_a, p, t)
    tz = ZoneInfo("Asia/Kolkata")
    # place the bill at 23:30 IST yesterday == 18:00 UTC yesterday
    local_yday = (utcnow().astimezone(tz) - timedelta(days=1)).replace(hour=23, minute=30, second=0, microsecond=0)
    row = db.get(Bill, __import__("uuid").UUID(b["id"]))
    row.created_at = local_yday
    db.commit()
    today = utcnow().astimezone(tz).date()
    yday = today - timedelta(days=1)
    assert client.get(f"{API}/reports/dashboard?preset=today", headers=owner_a).json()["cards"]["bills"] == 0
    assert client.get(f"{API}/reports/dashboard?preset=yesterday", headers=owner_a).json()["cards"]["bills"] == 1
    assert client.get(f"{API}/reports/custom?from={yday}&to={yday}", headers=owner_a).json()["total_sales"] == "100.00"
    # same instant is "today" in a timezone far ahead (Pacific/Auckland is UTC+12/13)
    client.put(f"{API}/restaurant/settings", headers=owner_a, json={"timezone": "Pacific/Kiritimati"})
    local_k = local_yday.astimezone(ZoneInfo("Pacific/Kiritimati")).date()
    assert client.get(f"{API}/reports/custom?from={local_k}&to={local_k}", headers=owner_a).json()["bill_count"] == 1
    assert client.get(f"{API}/bills?from={yday}&to={yday}", headers=owner_a).json()["total"] in (0, 1)


def test_custom_range_validation(client, owner_a):
    assert client.get(f"{API}/reports/custom?from=2025-02-01&to=2025-01-01", headers=owner_a).status_code == 400
    assert client.get(f"{API}/reports/custom?from=2020-01-01&to=2025-01-01", headers=owner_a).status_code == 400
    assert client.get(f"{API}/reports/dashboard?preset=custom", headers=owner_a).status_code == 400
    assert client.get(f"{API}/reports/dashboard?preset=banana", headers=owner_a).status_code == 400


def test_csv_export(client, owner_a):
    _, p = make_menu(client, owner_a, "100")
    t = make_table(client, owner_a, "=cmd()")
    sale(client, owner_a, p, t)
    today = utcnow().astimezone(ZoneInfo("Asia/Kolkata")).date()
    r = client.get(f"{API}/reports/export.csv?from={today}&to={today}", headers=owner_a)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("Bill No,Date") and len(lines) == 2 and "'=cmd()" in lines[1]


def test_reports_isolated_per_restaurant(client, owner_a, owner_b):
    _, p = make_menu(client, owner_a, "100")
    t = make_table(client, owner_a)
    sale(client, owner_a, p, t)
    assert client.get(f"{API}/reports/daily", headers=owner_b).json()["total_sales"] == "0.00"
