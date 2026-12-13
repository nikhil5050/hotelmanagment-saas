import time
from datetime import timedelta

import jwt
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token, hash_password, utcnow, verify_password
from app.main import app
from app.models import RefreshToken, Restaurant, RestaurantMembership, RestaurantSettings, Subscription, User
from tests.conftest import PASSWORD, register

API = "/api/v1"


def test_register_creates_everything(client, db):
    h = register(client, "x@x.com", "Spice Hub")
    assert db.query(User).count() == 1 and db.query(Restaurant).count() == 1
    assert db.query(RestaurantMembership).one().role == "owner"
    assert db.query(RestaurantSettings).count() == 1
    assert db.query(Subscription).one().status == "trial"
    me = client.get(f"{API}/auth/me", headers=h).json()
    assert me["restaurant_name"] == "Spice Hub" and me["subscription_status"] == "trial" and me["subscription_allows_write"] is True


def test_register_validation(client):
    base = {"owner_name": "O", "restaurant_name": "R1", "email": "bad", "phone": "98765", "password": "short", "confirm_password": "nope"}
    r = client.post(f"{API}/auth/register", json=base)
    assert r.status_code == 422
    assert client.post(f"{API}/auth/register", json={**base, "owner_name": "Owner", "email": "a@a.com", "phone": "9876543210", "password": PASSWORD, "confirm_password": "Different1"}).status_code == 422


def test_duplicate_email(client):
    register(client, "d@d.com")
    r = client.post(f"{API}/auth/register", json={"owner_name": "Owner", "restaurant_name": "R2", "email": "D@d.com", "phone": "9876543210", "password": PASSWORD, "confirm_password": PASSWORD})
    assert r.status_code == 409


def test_password_is_hashed(client, db):
    register(client, "h@h.com")
    u = db.query(User).one()
    assert u.password_hash != PASSWORD and u.password_hash.startswith("$2")
    assert verify_password(PASSWORD, u.password_hash) and not verify_password("wrong", u.password_hash)


def test_login_valid_and_invalid(client):
    register(client, "l@l.com")
    c = TestClient(app)
    assert c.post(f"{API}/auth/login", json={"email": "l@l.com", "password": PASSWORD}).status_code == 200
    assert c.post(f"{API}/auth/login", json={"email": "l@l.com", "password": "wrongpass1"}).status_code == 401
    assert c.post(f"{API}/auth/login", json={"email": "nobody@l.com", "password": PASSWORD}).status_code == 401


def test_unauthorized_access(client):
    assert client.get(f"{API}/tables").status_code == 401
    assert client.get(f"{API}/tables", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_expired_token_rejected(client, db):
    register(client, "e@e.com")
    u = db.query(User).one()
    expired = jwt.encode({"sub": str(u.id), "aud": "owner", "type": "access", "exp": utcnow() - timedelta(minutes=1)}, settings.JWT_SECRET_KEY, algorithm="HS256")
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_refresh_rotation_and_reuse_detection(client, db):
    register(client, "r@r.com")
    old = client.cookies.get("rt_owner")
    assert old
    r1 = client.post(f"{API}/auth/refresh")
    assert r1.status_code == 200
    new = client.cookies.get("rt_owner")
    assert new != old
    # replaying the OLD token => rejected AND whole family revoked
    attacker = TestClient(app)
    attacker.cookies.set("rt_owner", old)
    assert attacker.post(f"{API}/auth/refresh").status_code == 401
    assert client.post(f"{API}/auth/refresh").status_code == 401  # legit user's newer token is revoked too


def test_logout_revokes(client):
    register(client, "o@o.com")
    tok = client.cookies.get("rt_owner")
    assert client.post(f"{API}/auth/logout").status_code == 200
    c = TestClient(app)
    c.cookies.set("rt_owner", tok)
    assert c.post(f"{API}/auth/refresh").status_code == 401


def test_owner_cannot_use_admin_api_and_vice_versa(client, owner_a, admin_headers):
    assert client.get(f"{API}/admin/dashboard", headers=owner_a).status_code == 403 or client.get(f"{API}/admin/dashboard", headers=owner_a).status_code == 401
    assert client.get(f"{API}/tables", headers=admin_headers).status_code == 401  # audience mismatch
    # owner credentials rejected on the admin login
    assert client.post(f"{API}/admin/auth/login", json={"email": "a@a.com", "password": PASSWORD}).status_code == 401


def test_owner_token_with_admin_audience_rejected(client, db, owner_a):
    u = db.query(User).filter_by(email="a@a.com").one()
    forged = create_access_token(str(u.id), "admin")
    assert client.get(f"{API}/admin/dashboard", headers={"Authorization": f"Bearer {forged}"}).status_code == 403


def test_login_rate_limit(client, monkeypatch):
    from app.utils.ratelimit import limiter
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT", 3)
    for _ in range(3):
        client.post(f"{API}/auth/login", json={"email": "z@z.com", "password": "whatever1"})
    assert client.post(f"{API}/auth/login", json={"email": "z@z.com", "password": "whatever1"}).status_code == 429


def test_password_reset_flow(client, db, monkeypatch):
    register(client, "p@p.com")
    from app.services import auth_service
    u = db.query(User).one()
    token = auth_service.create_reset_token(db, u)
    db.commit()
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "NewPass123"}).status_code == 200
    assert client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "NewPass456"}).status_code == 400  # single use
    c = TestClient(app)
    assert c.post(f"{API}/auth/login", json={"email": "p@p.com", "password": "NewPass123"}).status_code == 200
    # forgot-password never reveals whether an account exists
    a = client.post(f"{API}/auth/forgot-password", json={"email": "p@p.com"})
    b = client.post(f"{API}/auth/forgot-password", json={"email": "ghost@p.com"})
    assert a.json() == b.json() and a.status_code == b.status_code == 200


def test_change_password(client):
    h = register(client, "c@c.com")
    assert client.post(f"{API}/auth/change-password", headers=h, json={"current_password": "bad", "new_password": "NewPass123"}).status_code == 400
    assert client.post(f"{API}/auth/change-password", headers=h, json={"current_password": PASSWORD, "new_password": "NewPass123"}).status_code == 200
    assert TestClient(app).post(f"{API}/auth/login", json={"email": "c@c.com", "password": "NewPass123"}).status_code == 200
