def make_product(extra=None):
    base = {
        "sku": "FP-TST-001",
        "name": "Test Oil Filter",
        "category": "Oil Filters",
        "vehicle_type": "Truck",
        "unit_price": 500,
        "quantity": 20,
        "reorder_threshold": 5,
    }
    if extra:
        base.update(extra)
    return base


def test_create_list_update_delete_product(client, auth_headers):
    res = client.post("/products", headers=auth_headers, json=make_product())
    assert res.status_code == 201, res.text
    created = res.json()
    assert created["is_low_stock"] is False
    pid = created["id"]

    res = client.get("/products", headers=auth_headers, params={"search": "Oil"})
    assert res.status_code == 200
    assert res.json()["total"] >= 1

    res = client.put(f"/products/{pid}", headers=auth_headers, json={"quantity": 3})
    assert res.status_code == 200
    assert res.json()["is_low_stock"] is True

    assert client.delete(f"/products/{pid}", headers=auth_headers).status_code == 204
    assert client.get(f"/products/{pid}", headers=auth_headers).status_code == 404


def test_duplicate_sku_rejected(client, auth_headers):
    assert client.post("/products", headers=auth_headers, json=make_product()).status_code == 201
    res = client.post("/products", headers=auth_headers, json=make_product())
    assert res.status_code == 409


def test_validation(client, auth_headers):
    res = client.post("/products", headers=auth_headers, json={"sku": "X", "name": "N", "category": "C"})
    assert res.status_code == 422

    res = client.post("/products", headers=auth_headers, json=make_product({"quantity": -1}))
    assert res.status_code == 422


def test_low_stock_filter(client, auth_headers):
    client.post("/products", headers=auth_headers, json=make_product({"sku": "FP-TST-001", "quantity": 1}))
    client.post("/products", headers=auth_headers, json=make_product({"sku": "FP-TST-002", "quantity": 50}))
    low = client.get("/products", headers=auth_headers, params={"low_stock": "true"})
    assert low.status_code == 200
    assert all(item["is_low_stock"] for item in low.json()["items"])
