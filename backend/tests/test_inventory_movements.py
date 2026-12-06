def _make_product(db, sku, qty=10):
    from app.models import Product

    p = Product(sku=sku, name=f"Part {sku}", category="Bearings", unit_price=100, quantity=qty, reorder_threshold=5)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def test_manual_adjustment_records_movement(client, auth_headers, db):
    from app.models import InventoryMovement

    product = _make_product(db, sku="MOV-1", qty=10)
    res = client.put(f"/products/{product.id}", headers=auth_headers, json={"quantity": 14})
    assert res.status_code == 200
    assert res.json()["quantity"] == 14

    movements = db.query(InventoryMovement).filter(InventoryMovement.product_id == product.id).all()
    assert len(movements) == 1
    assert movements[0].movement_type == "manual_adjustment"
    assert movements[0].quantity_change == 4
    assert movements[0].previous_quantity == 10
    assert movements[0].new_quantity == 14


def test_leading_accuracy_after_purchase_and_sale(client, auth_headers, db):
    from app.models import InventoryMovement, Product, Supplier

    # Create a supplier + product with zero stock, then receive stock.
    supplier = Supplier(name="Test Supplier")
    db.add(supplier)
    db.flush()
    product = _make_product(db, sku="MOV-2", qty=0)

    po_res = client.post(
        "/purchase-orders",
        headers=auth_headers,
        json={
            "supplier_id": supplier.id,
            "items": [{"product_id": product.id, "quantity": 10, "unit_price": 50}],
        },
    )
    po = po_res.json()
    client.patch(f"/purchase-orders/{po['id']}/status", headers=auth_headers, json={"status": "ordered"})
    client.post(
        f"/purchase-orders/{po['id']}/receive",
        headers=auth_headers,
        json={"items": [{"item_id": po["items"][0]["id"], "quantity": 10}]},
    )
    db.refresh(product)
    assert product.quantity == 10

    # Create a sale and confirm it.
    cust_res = client.post("/customers", headers=auth_headers, json={"name": "Test Customer"})
    customer_id = cust_res.json()["id"]
    sale_res = client.post(
        "/sales",
        headers=auth_headers,
        json={"customer_id": customer_id, "items": [{"product_id": product.id, "quantity": 3}]},
    )
    sale = sale_res.json()
    client.patch(f"/sales/{sale['id']}/status", headers=auth_headers, json={"status": "confirmed"})
    db.refresh(product)
    assert product.quantity == 7

    movements = db.query(InventoryMovement).order_by(InventoryMovement.id.asc()).all()
    types = [m.movement_type for m in movements]
    assert types == ["purchase_received", "sale_confirmed"]

    # Ledger round-trips to current stock.
    assert movements[0].new_quantity == 10
    assert movements[1].previous_quantity == 10
    assert movements[1].new_quantity == 7


def test_movements_endpoint_filters_pagination(client, auth_headers, db):
    from app.models import InventoryMovement

    p1 = _make_product(db, sku="MOV-3", qty=5)
    p2 = _make_product(db, sku="MOV-4", qty=5)
    db.add(InventoryMovement(product_id=p1.id, movement_type="manual_adjustment", quantity_change=1, previous_quantity=5, new_quantity=6, description="a"))
    db.add(InventoryMovement(product_id=p2.id, movement_type="manual_adjustment", quantity_change=-1, previous_quantity=5, new_quantity=4, description="b"))
    db.commit()

    res = client.get("/inventory/movements", headers=auth_headers, params={"product_id": p1.id})
    assert res.status_code == 200
    assert res.json()["total"] == 1

    res = client.get(
        "/inventory/movements", headers=auth_headers, params={"movement_type": "manual_adjustment", "page_size": 1}
    )
    data = res.json()
    assert data["total"] == 2
    assert len(data["items"]) == 1

    # Auth required.
    res = client.get("/inventory/movements")
    assert res.status_code == 401
