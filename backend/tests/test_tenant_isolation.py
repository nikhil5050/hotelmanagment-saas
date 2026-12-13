from tests.conftest import make_menu, make_table

API = "/api/v1"


def _order(client, h, table, product, qty=1):
    r = client.post(f"{API}/orders", headers=h, json={"table_id": table["id"], "items": [{"product_id": product["id"], "quantity": qty}]})
    assert r.status_code == 201, r.text
    return r.json()


def test_cross_restaurant_access_blocked(client, owner_a, owner_b):
    from fastapi.testclient import TestClient
    from app.main import app
    cat_a, prod_a = make_menu(client, owner_a)
    tab_a = make_table(client, owner_a)
    order_a = _order(client, owner_a, tab_a, prod_a)
    bill = client.post(f"{API}/bills/finalize", headers=owner_a, json={"order_id": order_a["id"], "payment_method": "cash", "idempotency_key": "key-aaaaaaaa"}).json()

    b = owner_b
    # reads: B sees none of A's data, and direct-ID access is "not found" (no existence leak)
    assert client.get(f"{API}/products", headers=b).json()["total"] == 0
    assert client.get(f"{API}/tables", headers=b).json() == []
    assert client.get(f"{API}/categories", headers=b).json() == []
    assert client.get(f"{API}/products/{prod_a['id']}", headers=b).status_code == 404
    assert client.get(f"{API}/orders/{order_a['id']}", headers=b).status_code == 404
    assert client.get(f"{API}/bills/{bill['id']}", headers=b).status_code == 404
    assert client.get(f"{API}/bills/{bill['id']}/print", headers=b).status_code == 404
    assert client.get(f"{API}/bills", headers=b).json()["total"] == 0
    # writes
    assert client.put(f"{API}/products/{prod_a['id']}", headers=b, json={"category_id": cat_a["id"], "name": "Hacked", "price": "1"}).status_code in (404,)
    assert client.delete(f"{API}/products/{prod_a['id']}", headers=b).status_code == 404
    assert client.patch(f"{API}/products/{prod_a['id']}/availability", headers=b, json={"is_available": False}).status_code == 404
    assert client.put(f"{API}/tables/{tab_a['id']}", headers=b, json={"capacity": 99}).status_code == 404
    assert client.post(f"{API}/bills/{bill['id']}/void", headers=b, json={"reason": "malicious"}).status_code == 404
    assert client.post(f"{API}/bills/preview", headers=b, json={"order_id": order_a["id"]}).status_code == 404
    # B cannot order A's product on B's own table, nor use A's category for a B product
    tab_b = make_table(client, b)
    r = client.post(f"{API}/orders", headers=b, json={"table_id": tab_b["id"], "items": [{"product_id": prod_a["id"], "quantity": 1}]})
    assert r.status_code == 404
    assert client.post(f"{API}/orders", headers=b, json={"table_id": tab_a["id"], "items": [{"product_id": prod_a["id"], "quantity": 1}]}).status_code == 404
    assert client.post(f"{API}/products", headers=b, json={"category_id": cat_a["id"], "name": "X", "price": "5"}).status_code == 404
    # A's data is untouched
    assert client.get(f"{API}/products/{prod_a['id']}", headers=owner_a).json()["name"] == "Paneer"


def test_client_supplied_restaurant_id_is_ignored(client, owner_a, owner_b):
    me_b = client.get(f"{API}/auth/me", headers=owner_b).json()
    me_a = client.get(f"{API}/auth/me", headers=owner_a).json()
    r = client.post(f"{API}/categories", headers=owner_b, json={"name": "Sneaky", "restaurant_id": me_a["restaurant_id"]})
    assert r.status_code == 201
    assert [c["name"] for c in client.get(f"{API}/categories", headers=owner_a).json()] == []
    assert [c["name"] for c in client.get(f"{API}/categories", headers=owner_b).json()] == ["Sneaky"]


def test_same_table_number_allowed_across_restaurants(client, owner_a, owner_b):
    make_table(client, owner_a, "1")
    make_table(client, owner_b, "1")
