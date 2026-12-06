def _make_supplier(client, auth_headers):
    res = client.post(
        "/suppliers",
        headers=auth_headers,
        json={"name": "Kaveri Components", "city": "Coimbatore"},
    )
    return res.json()["id"]


def _make_product(db, sku="PO-PROD", qty=10, threshold=5):
    from app.models import Product

    p = Product(sku=sku, name="Test Product", category="Oil Filters", unit_price=100, quantity=qty, reorder_threshold=threshold)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _make_po(client, auth_headers, supplier_id, product_id, qty=10, price=100):
    res = client.post(
        "/purchase-orders",
        headers=auth_headers,
        json={
            "supplier_id": supplier_id,
            "items": [{"product_id": product_id, "quantity": qty, "unit_price": price}],
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_purchase_order_create_list_get(client, auth_headers, db):
    supplier_id = _make_supplier(client, auth_headers)
    product = _make_product(db, sku="POC-1")

    po = _make_po(client, auth_headers, supplier_id, product.id)
    assert po["status"] == "draft"
    assert po["total_amount"] == 1000
    assert len(po["items"]) == 1

    res = client.get("/purchase-orders", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["total"] == 1

    res = client.get(f"/purchase-orders/{po['id']}", headers=auth_headers)
    assert res.status_code == 200

    # Unknown supplier -> 404
    res = client.post(
        "/purchase-orders",
        headers=auth_headers,
        json={"supplier_id": 99999, "items": [{"product_id": product.id, "quantity": 1, "unit_price": 50}]},
    )
    assert res.status_code == 404


def test_purchase_order_status_transitions(client, auth_headers, db):
    supplier_id = _make_supplier(client, auth_headers)
    product = _make_product(db, sku="POC-2")
    po = _make_po(client, auth_headers, supplier_id, product.id)
    pid = po["id"]

    # draft -> ordered
    res = client.patch(f"/purchase-orders/{pid}/status", headers=auth_headers, json={"status": "ordered"})
    assert res.status_code == 200
    assert res.json()["status"] == "ordered"

    # ordered -> cancelled
    res = client.patch(f"/purchase-orders/{pid}/status", headers=auth_headers, json={"status": "cancelled"})
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    # cancelled -> anything else rejected
    res = client.patch(f"/purchase-orders/{pid}/status", headers=auth_headers, json={"status": "ordered"})
    assert res.status_code == 400

    # draft -> received is not a valid manual transition
    po2 = _make_po(client, auth_headers, supplier_id, product.id)
    res = client.patch(f"/purchase-orders/{po2['id']}/status", headers=auth_headers, json={"status": "received"})
    assert res.status_code == 400


def test_po_partial_then_complete_receipt(client, auth_headers, db):
    from app.models import InventoryMovement

    supplier_id = _make_supplier(client, auth_headers)
    product = _make_product(db, sku="POC-3", qty=0)
    po = _make_po(client, auth_headers, supplier_id, product.id, qty=10)
    pid = po["id"]
    item_id = po["items"][0]["id"]

    client.patch(f"/purchase-orders/{pid}/status", headers=auth_headers, json={"status": "ordered"})

    # Partial receipt: 4 of 10
    res = client.post(
        f"/purchase-orders/{pid}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": item_id, "quantity": 4}]},
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "partially_received"
    assert res.json()["items"][0]["received_quantity"] == 4

    db.refresh(product)
    assert product.quantity == 4

    movements = db.query(InventoryMovement).filter(InventoryMovement.ref_id == pid).all()
    assert len(movements) == 1
    assert movements[0].movement_type == "purchase_received"
    assert movements[0].quantity_change == 4
    assert movements[0].previous_quantity == 0
    assert movements[0].new_quantity == 4

    # Complete receipt: remaining 6
    res = client.post(
        f"/purchase-orders/{pid}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": item_id, "quantity": 6}]},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "received"
    db.refresh(product)
    assert product.quantity == 10


def test_po_over_receipt_rejected(client, auth_headers, db):
    supplier_id = _make_supplier(client, auth_headers)
    product = _make_product(db, sku="POC-4", qty=0)
    po = _make_po(client, auth_headers, supplier_id, product.id, qty=5)
    item_id = po["items"][0]["id"]
    client.patch(f"/purchase-orders/{po['id']}/status", headers=auth_headers, json={"status": "ordered"})

    res = client.post(
        f"/purchase-orders/{po['id']}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": item_id, "quantity": 6}]},
    )
    assert res.status_code == 400
    db.refresh(product)
    assert product.quantity == 0


def test_po_cancelled_cannot_receive(client, auth_headers, db):
    supplier_id = _make_supplier(client, auth_headers)
    product = _make_product(db, sku="POC-5", qty=0)
    po = _make_po(client, auth_headers, supplier_id, product.id)
    client.patch(f"/purchase-orders/{po['id']}/status", headers=auth_headers, json={"status": "cancelled"})

    res = client.post(
        f"/purchase-orders/{po['id']}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": po["items"][0]["id"], "quantity": 1}]},
    )
    assert res.status_code == 400


def test_po_duplicate_receipt_no_double_stock(client, auth_headers, db):
    supplier_id = _make_supplier(client, auth_headers)
    product = _make_product(db, sku="POC-6", qty=0)
    po = _make_po(client, auth_headers, supplier_id, product.id, qty=5)
    item_id = po["items"][0]["id"]
    client.patch(f"/purchase-orders/{po['id']}/status", headers=auth_headers, json={"status": "ordered"})

    client.post(
        f"/purchase-orders/{po['id']}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": item_id, "quantity": 5}]},
    )
    db.refresh(product)
    assert product.quantity == 5

    # Attempting to receive again on a fully received line exceeds outstanding.
    res = client.post(
        f"/purchase-orders/{po['id']}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": item_id, "quantity": 1}]},
    )
    assert res.status_code == 400
    db.refresh(product)
    assert product.quantity == 5
