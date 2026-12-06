def test_inventory_summary(client, auth_headers):
    res = client.get("/inventory/summary", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_products"] == 0
    assert data["total_value"] == 0
    assert data["low_stock_count"] == 0
    assert data["categories"] == []


def test_inventory_calculations(client, auth_headers, db):
    from app.models import Product
    from app.database import get_db
    from sqlalchemy.orm import Session

    db.add(Product(sku="A1", name="Oil Filter A", category="Oil Filters", unit_price=100, quantity=4, reorder_threshold=5))
    db.add(Product(sku="B1", name="Bearing B", category="Bearings", unit_price=200, quantity=10, reorder_threshold=5))
    db.commit()

    res = client.get("/inventory/summary", headers=auth_headers)
    data = res.json()
    assert data["total_products"] == 2
    assert data["total_value"] == 4 * 100 + 10 * 200
    assert data["low_stock_count"] == 1  # only A is low stock
    assert {item["category"] for item in data["categories"]} == {"Oil Filters", "Bearings"}
