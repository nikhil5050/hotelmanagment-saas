from datetime import timedelta

from app.core.security import utcnow
from app.models import AuditLog, Subscription
from tests.conftest import PASSWORD, make_menu, make_table, register

API = "/api/v1"


def rid(client, h):
    return client.get(f"{API}/auth/me", headers=h).json()["restaurant_id"]


def sub_of(client, h):
    return client.get(f"{API}/subscription", headers=h).json()


def test_trial_starts_and_owner_sees_details(client, owner_a):
    s = sub_of(client, owner_a)
    assert s["subscription"]["status"] == "trial" and 13 <= s["subscription"]["days_remaining"] <= 14
    assert "manual verification" in s["renewal_instructions"]


def test_owner_cannot_see_other_restaurants_payments(client, owner_a, owner_b, admin_headers, plan):
    client.post(f"{API}/admin/subscription-payments", headers=admin_headers, json={"restaurant_id": rid(client, owner_a), "plan_id": str(plan.id), "amount": "999", "method": "upi", "payment_date": "2026-01-01"})
    assert len(sub_of(client, owner_a)["payments"]) == 1 and sub_of(client, owner_b)["payments"] == []


def test_full_manual_payment_activation_flow(client, owner_a, admin_headers, plan, db):
    r = rid(client, owner_a)
    pay = client.post(f"{API}/admin/subscription-payments", headers=admin_headers, json={
        "restaurant_id": r, "plan_id": str(plan.id), "amount": "999.00", "method": "upi", "reference_number": "UPI123", "payment_date": "2026-01-01", "notes": "paid via GPay"})
    assert pay.status_code == 201 and pay.json()["is_verified"] is False and pay.json()["reference_number"] == "UPI123"
    # cannot renew with an unverified payment
    bad = client.post(f"{API}/admin/subscription-payments", headers=admin_headers, json={"restaurant_id": r, "plan_id": str(plan.id), "amount": "1", "method": "cash", "payment_date": "2026-01-01", "renew": True})
    assert bad.status_code == 400
    v = client.post(f"{API}/admin/subscription-payments/{pay.json()['id']}/verify", headers=admin_headers)
    assert v.json()["is_verified"] and v.json()["verified_by_name"] == "Admin"
    # activate + verified payment + renew in one step
    ok = client.post(f"{API}/admin/subscription-payments", headers=admin_headers, json={"restaurant_id": r, "plan_id": str(plan.id), "amount": "999", "method": "bank_transfer",
                                                                                           "reference_number": "NEFT9", "payment_date": "2026-01-02", "verify": True, "renew": True})
    assert ok.status_code == 201
    s = sub_of(client, owner_a)["subscription"]
    assert s["status"] == "active" and s["plan_name"] == "Monthly" and 29 <= s["days_remaining"] <= 31
    actions = {a.action for a in db.query(AuditLog).all()}
    assert {"subscription_payment.recorded", "subscription_payment.verified", "subscription.assigned"} <= actions


def test_expiry_blocks_orders_and_billing_but_keeps_history(client, owner_a, db):
    cat, p = make_menu(client, owner_a)
    t = make_table(client, owner_a)
    o = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [{"product_id": p["id"], "quantity": 1}]}).json()
    b = client.post(f"{API}/bills/finalize", headers=owner_a, json={"order_id": o["id"], "payment_method": "cash", "idempotency_key": "before-expiry-1"}).json()
    o2 = client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [{"product_id": p["id"], "quantity": 1}]}).json()
    sub = db.query(Subscription).one()
    sub.expiry_date = utcnow() - timedelta(days=1)
    db.commit()

    me = client.get(f"{API}/auth/me", headers=owner_a).json()
    assert me["subscription_status"] == "expired" and me["subscription_allows_write"] is False
    # restricted
    assert client.post(f"{API}/orders", headers=owner_a, json={"table_id": t["id"], "items": [{"product_id": p["id"], "quantity": 1}]}).status_code == 402
    assert client.post(f"{API}/orders/{o2['id']}/items", headers=owner_a, json={"items": [{"product_id": p["id"], "quantity": 1}]}).status_code == 402
    assert client.post(f"{API}/bills/finalize", headers=owner_a, json={"order_id": o2["id"], "payment_method": "cash", "idempotency_key": "after-expiry-1"}).status_code == 402
    # still allowed: history, reprint, reports, export, subscription page, menu viewing, support
    assert client.get(f"{API}/bills", headers=owner_a).json()["total"] == 1
    assert client.get(f"{API}/bills/{b['id']}/print", headers=owner_a).status_code == 200
    assert client.get(f"{API}/reports/daily", headers=owner_a).status_code == 200
    assert client.get(f"{API}/reports/export.csv?from=2020-01-01&to=2020-01-02", headers=owner_a).status_code == 200
    assert client.get(f"{API}/products", headers=owner_a).status_code == 200
    s = sub_of(client, owner_a)["subscription"]
    assert s["status"] == "expired" and s["days_remaining"] == 0
    assert client.post(f"{API}/support", headers=owner_a, json={"subject": "Renew please", "message": "paid via UPI"}).status_code == 201


def test_renewal_after_expiry_restores_access(client, owner_a, admin_headers, plan, db):
    r = rid(client, owner_a)
    sub = db.query(Subscription).one()
    sub.expiry_date = utcnow() - timedelta(days=3)
    db.commit()
    a = client.post(f"{API}/admin/subscriptions", headers=admin_headers, json={"restaurant_id": r, "plan_id": str(plan.id), "billing_cycle": "monthly"})
    assert a.status_code == 201 and a.json()["status"] == "active"
    sub_id = a.json()["id"]
    before = a.json()["days_remaining"]
    # renewing early extends from the CURRENT expiry (no lost days)
    rn = client.post(f"{API}/admin/subscriptions/{sub_id}/renew", headers=admin_headers, json={})
    assert rn.json()["days_remaining"] >= before + 29
    assert client.get(f"{API}/auth/me", headers=owner_a).json()["subscription_allows_write"] is True


def test_yearly_cycle_duration(client, owner_a, admin_headers, plan):
    r = rid(client, owner_a)
    a = client.post(f"{API}/admin/subscriptions", headers=admin_headers, json={"restaurant_id": r, "plan_id": str(plan.id), "billing_cycle": "yearly"}).json()
    assert 364 <= a["days_remaining"] <= 365


def test_suspend_cancel_extend_reactivate(client, owner_a, admin_headers, plan):
    r = rid(client, owner_a)
    sid = client.post(f"{API}/admin/subscriptions", headers=admin_headers, json={"restaurant_id": r, "plan_id": str(plan.id)}).json()["id"]
    act = lambda **kw: client.post(f"{API}/admin/subscriptions/{sid}/action", headers=admin_headers, json=kw)
    assert act(action="suspend").json()["status"] == "suspended"
    assert client.get(f"{API}/auth/me", headers=owner_a).json()["subscription_allows_write"] is False
    assert act(action="reactivate").json()["status"] == "active"
    assert act(action="cancel").json()["status"] == "cancelled"
    assert act(action="extend", extend_days=10).json()["days_remaining"] >= 38
    assert act(action="nonsense").status_code == 400


def test_restaurant_suspension_by_admin(client, owner_a, admin_headers):
    r = rid(client, owner_a)
    assert client.patch(f"{API}/admin/restaurants/{r}/status", headers=admin_headers, json={"is_active": False, "reason": "non-payment"}).status_code == 200
    me = client.get(f"{API}/auth/me", headers=owner_a).json()
    assert me["restaurant_active"] is False and me["subscription_allows_write"] is False
    cat = client.post(f"{API}/categories", headers=owner_a, json={"name": "x"})  # non-order endpoints still work
    assert cat.status_code == 201
    client.patch(f"{API}/admin/restaurants/{r}/status", headers=admin_headers, json={"is_active": True})
    assert client.get(f"{API}/auth/me", headers=owner_a).json()["subscription_allows_write"] is True


def test_plan_management_and_admin_dashboard(client, owner_a, owner_b, admin_headers, plan):
    p = client.post(f"{API}/admin/plans", headers=admin_headers, json={"name": "Yearly", "monthly_price": "0", "yearly_price": "9600", "features": ["x"]})
    assert p.status_code == 201
    assert client.post(f"{API}/admin/plans", headers=admin_headers, json={"name": "Yearly", "monthly_price": "0", "yearly_price": "1"}).status_code == 400
    up = client.put(f"{API}/admin/plans/{p.json()['id']}", headers=admin_headers, json={"name": "Yearly", "monthly_price": "0", "yearly_price": "9000", "is_active": False})
    assert up.json()["yearly_price"] == "9000.00" and up.json()["is_active"] is False
    r = rid(client, owner_a)
    client.post(f"{API}/admin/subscriptions", headers=admin_headers, json={"restaurant_id": r, "plan_id": str(plan.id)})
    client.post(f"{API}/admin/subscription-payments", headers=admin_headers, json={"restaurant_id": r, "amount": "999", "method": "cash", "payment_date": "2026-01-01"})
    d = client.get(f"{API}/admin/dashboard", headers=admin_headers).json()
    assert d["total_restaurants"] == 2 and d["active_restaurants"] == 2
    assert d["monthly_recurring_value"] == "999.00" and d["total_recorded_payments"] == "999.00" and d["total_verified_payments"] == "0.00"


def test_admin_lists_search_and_audit(client, owner_a, owner_b, admin_headers):
    lst = client.get(f"{API}/admin/restaurants?q=Restaurant A", headers=admin_headers).json()
    assert lst["total"] == 1 and lst["items"][0]["owner_email"] == "a@a.com"
    assert client.get(f"{API}/admin/restaurants?q=b@b.com", headers=admin_headers).json()["total"] == 1
    assert client.get(f"{API}/admin/restaurants/{lst['items'][0]['id']}", headers=admin_headers).json()["subscription"]["status"] == "trial"
    logs = client.get(f"{API}/admin/audit-logs?action=admin.login", headers=admin_headers).json()
    assert logs["total"] == 1
    assert client.get(f"{API}/admin/subscriptions", headers=admin_headers).json()["total"] == 2


def test_owner_cannot_reach_any_admin_endpoint(client, owner_a):
    for path in ("dashboard", "restaurants", "plans", "subscriptions", "subscription-payments", "support", "audit-logs"):
        assert client.get(f"{API}/admin/{path}", headers=owner_a).status_code in (401, 403), path
    assert client.post(f"{API}/admin/subscription-payments", headers=owner_a, json={}).status_code in (401, 403)


def test_support_flow(client, owner_a, admin_headers):
    s = client.post(f"{API}/support", headers=owner_a, json={"subject": "Printer issue", "message": "Receipt cut off"}).json()
    assert "admin_notes" not in s
    lst = client.get(f"{API}/admin/support", headers=admin_headers).json()
    assert lst["total"] == 1 and lst["items"][0]["restaurant_name"] == "Restaurant A"
    up = client.patch(f"{API}/admin/support/{s['id']}", headers=admin_headers, json={"status": "resolved", "admin_notes": "internal"}).json()
    assert up["status"] == "resolved"
    assert client.get(f"{API}/support", headers=owner_a).json()[0]["status"] == "resolved"
    assert "admin_notes" not in client.get(f"{API}/support", headers=owner_a).json()[0]


def test_zero_trial_policy_requires_admin_activation(client, monkeypatch, admin_headers, plan):
    from app.core.config import settings
    monkeypatch.setattr(settings, "TRIAL_DAYS", 0)
    h = register(client, "new@z.com", "Zero")
    assert client.get(f"{API}/auth/me", headers=h).json()["subscription_allows_write"] is False
    client.post(f"{API}/admin/subscriptions", headers=admin_headers, json={"restaurant_id": rid(client, h), "plan_id": str(plan.id)})
    assert client.get(f"{API}/auth/me", headers=h).json()["subscription_allows_write"] is True


def test_admin_me_shape(client, admin_headers):
    me = client.get(f"{API}/admin/me", headers=admin_headers).json()
    assert me["user"]["is_super_admin"] is True and me["user"]["email"] == "admin@x.com"
