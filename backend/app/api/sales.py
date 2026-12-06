from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.customer import Customer
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderItem
from app.schemas.sales import SalesOrderCreate, SalesOrderRead, SalesStatusUpdate
from app.services.activity import log_activity
from app.services.events import publish_event
from app.services.sales import cancel_order, confirm_order, fulfil_order, validate_status_transition

router = APIRouter(prefix="/sales", tags=["sales"], dependencies=[Depends(get_current_user)])


def _to_read(order: SalesOrder) -> SalesOrderRead:
    return SalesOrderRead(
        id=order.id,
        order_number=order.order_number,
        customer_id=order.customer_id,
        customer_name=order.customer.name if order.customer else None,
        status=order.status,
        total_amount=order.total_amount,
        created_at=order.created_at,
        items=[
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product.name if item.product else None,
                "sku": item.product.sku if item.product else None,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            }
            for item in order.items
        ],
    )


def _get_order(db: Session, order_id: int) -> SalesOrder:
    order = db.get(SalesOrder, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Sales order not found")
    return order


@router.get("", response_model=dict)
def list_sales(
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(SalesOrder)
    if status:
        query = query.filter(SalesOrder.status == status)
    total = query.count()
    orders = (
        query.order_by(SalesOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_to_read(o) for o in orders], total, page, page_size)


@router.get("/{order_id}", response_model=SalesOrderRead)
def get_sale(order_id: int, db: Annotated[Session, Depends(get_db)]):
    return _to_read(_get_order(db, order_id))


@router.post("", response_model=SalesOrderRead, status_code=201)
def create_sale(body: SalesOrderCreate, db: Annotated[Session, Depends(get_db)]):
    if db.get(Customer, body.customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    last = db.query(SalesOrder).order_by(SalesOrder.id.desc()).first()
    next_id = (last.id + 1) if last else 1
    order = SalesOrder(
        order_number=f"FP-{next_id:05d}", customer_id=body.customer_id, status="pending"
    )
    db.add(order)
    db.flush()

    total = 0.0
    for entry in body.items:
        product = db.get(Product, entry.product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        if entry.quantity <= 0:
            raise HTTPException(status_code=400, detail="Item quantity must be greater than zero")
        line_total = product.unit_price * entry.quantity
        total += line_total
        db.add(
            SalesOrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=entry.quantity,
                unit_price=product.unit_price,
                line_total=line_total,
            )
        )

    order.total_amount = total
    log_activity(db, "sales_order", "created", f"Order {order.order_number} for total ₹{total:,.2f}")
    publish_event(
        db,
        "sales.order_created",
        aggregate_type="sales_order",
        aggregate_id=str(order.id),
        payload={
            "order_id": order.id,
            "order_number": order.order_number,
            "customer_id": order.customer_id,
            "total_amount": total,
        },
    )
    db.commit()
    db.refresh(order)
    return _to_read(order)


@router.patch("/{order_id}/status", response_model=SalesOrderRead)
def update_sale_status(
    order_id: int, body: SalesStatusUpdate, db: Annotated[Session, Depends(get_db)]
):
    order = _get_order(db, order_id)
    validate_status_transition(order, body.status)

    if body.status == "confirmed":
        confirm_order(db, order)
    elif body.status == "fulfilled":
        fulfil_order(db, order)
    elif body.status == "cancelled":
        cancel_order(db, order)

    log_activity(db, "sales_order", "status", f"Order {order.order_number} -> {body.status}")
    db.commit()
    db.refresh(order)
    return _to_read(order)
