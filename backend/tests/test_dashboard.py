from app.models import Activity, Customer, Product, SalesOrder, SalesOrderItem


def _seed_small(db):
    customers = [
        Customer(name="One", follow_up_status="new"),
        Customer(name="Two", follow_up_status="contacted"),
    ]
    db.add_all(customers)
    db.flush()

    products = [
        Product(sku="P1", name="Filter", category="Oil Filters", unit_price=100, quantity=3, reorder_threshold=5),
        Product(sku="P2", name="Bearing", category="Bearings", unit_price=200, quantity=50, reorder_threshold=5),
    ]
    db.add_all(products)
    db.flush()

    order = SalesOrder(order_number="FP-00001", customer_id=customers[0].id, status="completed", total_amount=0)
    db.add(order)
    db.flush()
    db.add(SalesOrderItem(order_id=order.id, product_id=products[0].id, quantity=2, unit_price=100, line_total=200))
    order.total_amount = 200

    db.add(Activity(entity_type="product", action="created", description="Something"))
    db.commit()


def test_dashboard_metrics(client, auth_headers, db):
    _seed_small(db)
    res = client.get("/dashboard/metrics", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_customers"] == 2
    assert data["total_products"] == 2
    assert data["total_inventory_value"] == 3 * 100 + 50 * 200
    assert data["low_stock_products"] == 1  # P1 is low stock
    assert data["total_sales_orders"] == 1
    assert data["total_sales_revenue"] == 200
    assert len(data["category_summary"]) == 2
    assert data["category_summary"][0]["category"] == "Bearings"
    assert data["sales_by_status"]["completed"] == 1
    assert "monthly_sales" in data
    assert len(data["recent_activity"]) == 1
