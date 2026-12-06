from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.activity import Activity
from app.models.customer import Customer
from app.models.follow_up import FollowUp
from app.models.product import Product
from app.models.purchase_order import PurchaseOrder
from app.models.sales_order import SalesOrder
from app.schemas.activity import ActivityRead
from app.schemas.dashboard import CategorySummary, DashboardMetrics, SalesSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])


@router.get("/metrics", response_model=DashboardMetrics)
def dashboard_metrics(db: Annotated[Session, Depends(get_db)]):
    total_customers = db.query(func.count(Customer.id)).scalar() or 0
    total_products = db.query(func.count(Product.id)).scalar() or 0
    total_inventory_value = (
        db.query(func.coalesce(func.sum(Product.quantity * Product.unit_price), 0.0)).scalar()
    )
    low_stock_products = (
        db.query(func.count(Product.id)).filter(Product.quantity <= Product.reorder_threshold).scalar()
        or 0
    )
    total_sales_orders = db.query(func.count(SalesOrder.id)).scalar() or 0
    total_sales_revenue = (
        db.query(func.coalesce(func.sum(SalesOrder.total_amount), 0.0)).scalar()
    )
    total_purchase_orders = db.query(func.count(PurchaseOrder.id)).scalar() or 0
    pending_purchase_orders = (
        db.query(func.count(PurchaseOrder.id))
        .filter(PurchaseOrder.status.in_(["ordered", "partially_received"]))
        .scalar()
        or 0
    )
    pending_follow_ups = (
        db.query(func.count(FollowUp.id)).filter(FollowUp.status == "pending").scalar()
        or 0
    )
    from datetime import date

    overdue_follow_ups = (
        db.query(func.count(FollowUp.id))
        .filter(FollowUp.status == "pending", FollowUp.scheduled_date < date.today())
        .scalar()
        or 0
    )

    category_rows = (
        db.query(
            Product.category,
            func.count(Product.id),
            func.coalesce(func.sum(Product.quantity * Product.unit_price), 0.0),
        )
        .group_by(Product.category)
        .order_by(Product.category.asc())
        .all()
    )
    category_summary = [
        CategorySummary(category=r[0], product_count=r[1], inventory_value=r[2])
        for r in category_rows
    ]

    sales_status_rows = (
        db.query(SalesOrder.status, func.count(SalesOrder.id)).group_by(SalesOrder.status).all()
    )
    sales_by_status = {r[0]: r[1] for r in sales_status_rows}

    monthly_rows = (
        db.query(
            func.strftime("%Y-%m", SalesOrder.created_at),
            func.count(SalesOrder.id),
            func.coalesce(func.sum(SalesOrder.total_amount), 0.0),
        )
        .group_by(func.strftime("%Y-%m", SalesOrder.created_at))
        .order_by(func.strftime("%Y-%m", SalesOrder.created_at).asc())
        .all()
    )
    monthly_sales = [
        {"month": r[0], "orders": r[1], "revenue": r[2]} for r in monthly_rows
    ]

    recent = db.query(Activity).order_by(Activity.created_at.desc()).limit(10).all()

    recent_sales_rows = db.query(SalesOrder).order_by(SalesOrder.created_at.desc()).limit(5).all()
    recent_sales = [
        {
            "id": o.id,
            "order_number": o.order_number,
            "customer_name": o.customer.name if o.customer else None,
            "status": o.status,
            "total_amount": o.total_amount,
            "created_at": o.created_at,
        }
        for o in recent_sales_rows
    ]
    recent_po_rows = db.query(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).limit(5).all()
    recent_purchase_orders = [
        {
            "id": o.id,
            "po_number": o.po_number,
            "supplier_name": o.supplier.name if o.supplier else None,
            "status": o.status,
            "total_amount": o.total_amount,
            "created_at": o.created_at,
        }
        for o in recent_po_rows
    ]

    return DashboardMetrics(
        total_customers=total_customers,
        total_products=total_products,
        total_inventory_value=total_inventory_value,
        low_stock_products=low_stock_products,
        total_sales_orders=total_sales_orders,
        total_sales_revenue=total_sales_revenue,
        total_purchase_orders=total_purchase_orders,
        pending_purchase_orders=pending_purchase_orders,
        pending_follow_ups=pending_follow_ups,
        overdue_follow_ups=overdue_follow_ups,
        category_summary=category_summary,
        sales_by_status=sales_by_status,
        monthly_sales=monthly_sales,
        recent_activity=[ActivityRead.model_validate(a) for a in recent],
        recent_sales=recent_sales,
        recent_purchase_orders=recent_purchase_orders,
    )
