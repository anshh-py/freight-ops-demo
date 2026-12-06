def _make_customer(client, auth_headers, name="Acme Fleet"):
    res = client.post("/customers", headers=auth_headers, json={"name": name})
    return res.json()["id"]


def _make_product(db, sku, qty=20):
    from app.models import Product

    p = Product(sku=sku, name=f"Part {sku}", category="Bearings", unit_price=200, quantity=qty, reorder_threshold=5)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _create_sale(client, auth_headers, customer_id, product_id, qty):
    res = client.post(
        "/sales",
        headers=auth_headers,
        json={"customer_id": customer_id, "items": [{"product_id": product_id, "quantity": qty}]},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_sale_create_confirm_deducts_stock_once(client, auth_headers, db):
    from app.models import InventoryMovement

    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-1", qty=20)
    order = _create_sale(client, auth_headers, customer_id, product.id, 5)
    # New orders start as pending.
    assert order["status"] == "pending"
    assert order["total_amount"] == 1000

    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "confirmed"

    db.refresh(product)
    assert product.quantity == 15

    confirmed_movements = (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.ref_id == order["id"],
            InventoryMovement.movement_type == "sale_confirmed",
        )
        .all()
    )
    assert len(confirmed_movements) == 1
    assert confirmed_movements[0].quantity_change == -5
    assert confirmed_movements[0].previous_quantity == 20
    assert confirmed_movements[0].new_quantity == 15

    # Re-confirming is rejected and does not double-deduct.
    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    assert res.status_code == 400
    db.refresh(product)
    assert product.quantity == 15
    assert db.query(InventoryMovement).filter(InventoryMovement.movement_type == "sale_confirmed").count() == 1


def test_sale_insufficient_stock_rejected(client, auth_headers, db):
    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-2", qty=2)
    order = _create_sale(client, auth_headers, customer_id, product.id, 5)

    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    assert res.status_code == 400
    db.refresh(product)
    assert product.quantity == 2


def test_sale_zero_quantity_rejected(client, auth_headers, db):
    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-3", qty=10)
    res = client.post(
        "/sales",
        headers=auth_headers,
        json={"customer_id": customer_id, "items": [{"product_id": product.id, "quantity": 0}]},
    )
    # Pydantic rejects zero quantity with 422 before business validation.
    assert res.status_code == 422


def test_sale_cancel_confirmed_restores_stock_once(client, auth_headers, db):
    from app.models import InventoryMovement

    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-4", qty=20)
    order = _create_sale(client, auth_headers, customer_id, product.id, 6)

    client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    db.refresh(product)
    assert product.quantity == 14

    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "cancelled"})
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    db.refresh(product)
    assert product.quantity == 20

    restored = (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.ref_id == order["id"],
            InventoryMovement.movement_type == "sale_cancelled",
        )
        .all()
    )
    assert len(restored) == 1
    assert restored[0].quantity_change == 6

    # Cancelling again is rejected.
    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "cancelled"})
    assert res.status_code == 400
    db.refresh(product)
    assert product.quantity == 20


def test_sale_cancel_pending_no_stock_change(client, auth_headers, db):
    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-5", qty=20)
    order = _create_sale(client, auth_headers, customer_id, product.id, 4)

    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "cancelled"})
    assert res.status_code == 200
    db.refresh(product)
    assert product.quantity == 20


def test_sale_fulfil_does_not_deduct_again(client, auth_headers, db):
    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-6", qty=20)
    order = _create_sale(client, auth_headers, customer_id, product.id, 4)

    client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    db.refresh(product)
    assert product.quantity == 16

    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "fulfilled"})
    assert res.status_code == 200
    assert res.json()["status"] == "fulfilled"

    db.refresh(product)
    assert product.quantity == 16


def test_sale_invalid_transitions(client, auth_headers, db):
    customer_id = _make_customer(client, auth_headers)
    product = _make_product(db, sku="SAL-7", qty=20)
    order = _create_sale(client, auth_headers, customer_id, product.id, 2)

    # pending -> fulfilled is invalid.
    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "fulfilled"})
    assert res.status_code == 400

    # confirmed -> pending is invalid.
    client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    res = client.patch(f"/sales/{order['id']}/status", headers=auth_headers, json={"status": "pending"})
    assert res.status_code == 400
