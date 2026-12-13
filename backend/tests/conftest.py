import os
import tempfile
import uuid

_tmp = os.path.join(tempfile.gettempdir(), f"rms_test_{uuid.uuid4().hex}.db")
# Set TEST_DATABASE_URL to a SCRATCH PostgreSQL database (e.g. a Neon branch) to run the suite on Postgres.
# WARNING: the tests drop and recreate every table in that database.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}"
os.environ["APP_ENV"] = "test"
os.environ["LOGIN_RATE_LIMIT"] = "1000"
os.environ["TRIAL_DAYS"] = "14"
os.environ["BCRYPT_ROUNDS"] = "4"

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.main import app
from app.models import Base, Plan, User
from app.utils.ratelimit import limiter

PASSWORD = "Passw0rd!x"


_schema_ready = False


@pytest.fixture(autouse=True)
def fresh_db():
    """SQLite: rebuild per test (fast). PostgreSQL (remote): build once, then TRUNCATE per test."""
    global _schema_ready
    if engine.dialect.name == "postgresql":
        if not _schema_ready:
            Base.metadata.drop_all(engine)
            Base.metadata.create_all(engine)
            _schema_ready = True
        names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        with engine.begin() as c:
            c.exec_driver_sql(f"TRUNCATE {names} RESTART IDENTITY CASCADE")
    else:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    limiter.reset()
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def register(client, email="owner@a.com", restaurant="Restaurant A"):
    r = client.post("/api/v1/auth/register", json={
        "owner_name": "Owner", "restaurant_name": restaurant, "email": email, "phone": "9876543210",
        "password": PASSWORD, "confirm_password": PASSWORD})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def owner_a(client):
    return register(client, "a@a.com", "Restaurant A")


@pytest.fixture
def owner_b(client):
    c2 = TestClient(app)
    return register(c2, "b@b.com", "Restaurant B")


@pytest.fixture
def admin_headers(client, db):
    db.add(User(email="admin@x.com", full_name="Admin", password_hash=hash_password(PASSWORD), is_super_admin=True))
    db.commit()
    r = client.post("/api/v1/admin/auth/login", json={"email": "admin@x.com", "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def plan(db):
    p = Plan(name="Monthly", monthly_price=999, yearly_price=9999, features=["a"])
    db.add(p)
    db.commit()
    return p


def make_menu(client, h, price="100.00", gst=None):
    cat = client.post("/api/v1/categories", json={"name": "Mains"}, headers=h).json()
    body = {"category_id": cat["id"], "name": "Paneer", "price": price}
    if gst is not None:
        body["gst_rate"] = gst
    prod = client.post("/api/v1/products", json=body, headers=h)
    assert prod.status_code == 201, prod.text
    return cat, prod.json()


def make_table(client, h, number="1"):
    r = client.post("/api/v1/tables", json={"table_number": number, "capacity": 4}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()
