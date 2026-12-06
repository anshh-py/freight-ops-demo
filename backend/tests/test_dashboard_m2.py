from datetime import date, timedelta


def test_dashboard_extends_purchase_and_followup_metrics(client, auth_headers, db):
    from app.models import Customer, FollowUp, PurchaseOrder, PurchaseOrderItem, Supplier

    customer = Customer(name="DC Customer")
    db.add(customer)
    db.flush()
    supplier = Supplier(name="D Supplier")
    db.add(supplier)
    db.flush()
    db.add(PurchaseOrder(po_number="PO-T1", supplier_id=supplier.id, status="ordered", total_amount=100))
    db.add(PurchaseOrder(po_number="PO-T2", supplier_id=supplier.id, status="partially_received", total_amount=200))
    db.add(FollowUp(customer_id=customer.id, title="Overdue", scheduled_date=date.today() - timedelta(days=2), status="pending"))
    db.add(FollowUp(customer_id=customer.id, title="Pending", scheduled_date=date.today() + timedelta(days=2), status="pending"))
    db.commit()

    res = client.get("/dashboard/metrics", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_purchase_orders"] == 2
    assert data["pending_purchase_orders"] == 2  # ordered + partially_received
    assert data["pending_follow_ups"] == 2
    assert data["overdue_follow_ups"] == 1
    assert isinstance(data["recent_sales"], list)
    assert isinstance(data["recent_purchase_orders"], list)
