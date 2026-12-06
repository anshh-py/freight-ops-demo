from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.product import Product
from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem
from app.models.supplier import Supplier
from app.schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderRead,
    PurchaseOrderStatusUpdate,
    PurchaseReceiveRequest,
)
from app.services.activity import log_activity
from app.services.events import maybe_publish_low_stock, publish_event
from app.services.inventory import record_movement

router = APIRouter(
    prefix="/purchase-orders", tags=["purchase-orders"], dependencies=[Depends(get_current_user)]
)

PURCHASE_ORDER_STATUSES = ["draft", "ordered", "partially_received", "received", "cancelled"]

# Manual status transitions allowed via the status endpoint. Receiving changes
# status to partially_received/received automatically and is guarded separately.
PO_TRANSITIONS = {
    "draft": {"ordered", "cancelled"},
    "ordered": {"cancelled"},
    "partially_received": {"cancelled"},
    "received": set(),
    "cancelled": set(),
}


def _to_read(order: PurchaseOrder) -> PurchaseOrderRead:
    return PurchaseOrderRead(
        id=order.id,
        po_number=order.po_number,
        supplier_id=order.supplier_id,
        supplier_name=order.supplier.name if order.supplier else None,
        status=order.status,
        total_amount=order.total_amount,
        notes=order.notes,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=[
            {
                "id": item.id,
                "purchase_order_id": item.purchase_order_id,
                "product_id": item.product_id,
                "product_name": item.product.name if item.product else None,
                "sku": item.product.sku if item.product else None,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
                "received_quantity": item.received_quantity,
            }
            for item in order.items
        ],
    )


def _get_po(db: Session, po_id: int) -> PurchaseOrder:
    order = db.get(PurchaseOrder, po_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return order


@router.get("", response_model=dict)
def list_purchase_orders(
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(PurchaseOrder)
    if status:
        query = query.filter(PurchaseOrder.status == status)
    if supplier_id:
        query = query.filter(PurchaseOrder.supplier_id == supplier_id)
    total = query.count()
    orders = (
        query.order_by(PurchaseOrder.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_to_read(o) for o in orders], total, page, page_size)


@router.get("/{po_id}", response_model=PurchaseOrderRead)
def get_purchase_order(po_id: int, db: Annotated[Session, Depends(get_db)]):
    return _to_read(_get_po(db, po_id))


@router.post("", response_model=PurchaseOrderRead, status_code=201)
def create_purchase_order(body: PurchaseOrderCreate, db: Annotated[Session, Depends(get_db)]):
    if db.get(Supplier, body.supplier_id) is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    last = db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).first()
    next_id = (last.id + 1) if last else 1
    order = PurchaseOrder(
        po_number=f"PO-{next_id:05d}",
        supplier_id=body.supplier_id,
        status=body.status if body.status in PURCHASE_ORDER_STATUSES else "draft",
        notes=body.notes,
        total_amount=0.0,
    )
    db.add(order)
    db.flush()

    total = 0.0
    for entry in body.items:
        product = db.get(Product, entry.product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        line_total = entry.unit_price * entry.quantity
        total += line_total
        db.add(
            PurchaseOrderItem(
                purchase_order_id=order.id,
                product_id=product.id,
                quantity=entry.quantity,
                unit_price=entry.unit_price,
                line_total=line_total,
            )
        )

    order.total_amount = total
    log_activity(db, "purchase_order", "created", f"Purchase order {order.po_number} created")
    publish_event(
        db,
        "procurement.purchase_order_created",
        aggregate_type="purchase_order",
        aggregate_id=str(order.id),
        payload={"purchase_order_id": order.id, "po_number": order.po_number, "supplier_id": order.supplier_id},
    )
    if order.status == "ordered":
        publish_event(
            db,
            "procurement.purchase_order_ordered",
            aggregate_type="purchase_order",
            aggregate_id=str(order.id),
            payload={"purchase_order_id": order.id, "po_number": order.po_number},
        )
    db.commit()
    db.refresh(order)
    return _to_read(order)


@router.patch("/{po_id}/status", response_model=PurchaseOrderRead)
def update_purchase_order_status(
    po_id: int, body: PurchaseOrderStatusUpdate, db: Annotated[Session, Depends(get_db)]
):
    order = _get_po(db, po_id)
    new_status = body.status
    if new_status not in PURCHASE_ORDER_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid purchase order status: {new_status}")
    if new_status != order.status and new_status not in PO_TRANSITIONS.get(order.status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot move purchase order from '{order.status}' to '{new_status}'",
        )
    order.status = new_status
    log_activity(db, "purchase_order", "status", f"PO {order.po_number} -> {new_status}")
    if new_status == "ordered":
        publish_event(
            db,
            "procurement.purchase_order_ordered",
            aggregate_type="purchase_order",
            aggregate_id=str(order.id),
            payload={"purchase_order_id": order.id, "po_number": order.po_number},
        )
    db.commit()
    db.refresh(order)
    return _to_read(order)


@router.post("/{po_id}/receive", response_model=PurchaseOrderRead)
def receive_purchase_order(
    po_id: int, body: PurchaseReceiveRequest, db: Annotated[Session, Depends(get_db)]
):
    order = _get_po(db, po_id)
    if order.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cancelled purchase orders cannot be received")
    if order.status not in ("ordered", "partially_received"):
        raise HTTPException(
            status_code=400,
            detail="Only ordered or partially received purchase orders can be received",
        )

    items_by_id = {item.id: item for item in order.items}
    # Validate everything first so nothing is mutated on error.
    for recv in body.items:
        if recv.quantity <= 0:
            raise HTTPException(status_code=400, detail="Received quantity must be greater than zero")
        item = items_by_id.get(recv.item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Purchase order item not found")
        outstanding = item.quantity - item.received_quantity
        if recv.quantity > outstanding:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cannot receive more than outstanding quantity for "
                    f"'{item.product.name if item.product else item.product_id}' "
                    f"(outstanding: {outstanding})"
                ),
            )

    for recv in body.items:
        item = items_by_id[recv.item_id]
        product = db.get(Product, item.product_id)
        record_movement(
            db,
            product,
            "purchase_received",
            recv.quantity,
            ref_type="purchase_order",
            ref_id=order.id,
            description=f"PO {order.po_number} receipt: +{recv.quantity} units",
        )
        item.received_quantity += recv.quantity
        publish_event(
            db,
            "inventory.stock_received",
            aggregate_type="product",
            aggregate_id=str(product.id),
            payload={"product_id": product.id, "quantity": recv.quantity, "ref": "purchase_order", "ref_id": order.id},
        )
        maybe_publish_low_stock(db, product)

    all_received = all(item.received_quantity >= item.quantity for item in order.items)
    any_received = any(item.received_quantity > 0 for item in order.items)
    if all_received:
        order.status = "received"
    elif any_received:
        order.status = "partially_received"

    log_activity(db, "purchase_order", "received", f"Receipt recorded on PO {order.po_number}")
    if all_received:
        publish_event(
            db,
            "procurement.purchase_order_received",
            aggregate_type="purchase_order",
            aggregate_id=str(order.id),
            payload={"purchase_order_id": order.id, "po_number": order.po_number},
        )
    elif any_received:
        publish_event(
            db,
            "procurement.purchase_order_partially_received",
            aggregate_type="purchase_order",
            aggregate_id=str(order.id),
            payload={"purchase_order_id": order.id, "po_number": order.po_number},
        )
    db.commit()
    db.refresh(order)
    return _to_read(order)
