"""Sales order lifecycle rules.

An order is created as ``pending``. Stock is deducted exactly once on the
``pending -> confirmed`` transition and restored exactly once if a confirmed
order is cancelled. Fulfilling never touches stock. All mutations happen in a
single database transaction (the caller commits once at the end).
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderItem
from app.services.events import maybe_publish_low_stock, publish_event
from app.services.inventory import record_movement

# Valid status set for the sales workflow.
SALES_STATUSES = {"pending", "confirmed", "fulfilled", "cancelled"}

# {from_status: set(to_status)}
SALES_TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"fulfilled", "cancelled"},
    "fulfilled": set(),
    "cancelled": set(),
}


def _has_movement(db: Session, order_id: int, movement_type: str) -> bool:
    from app.models.inventory_movement import InventoryMovement

    return (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.ref_type == "sales_order",
            InventoryMovement.ref_id == order_id,
            InventoryMovement.movement_type == movement_type,
        )
        .first()
        is not None
    )


def validate_status_transition(order: SalesOrder, new_status: str) -> None:
    if new_status not in SALES_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid sales status: {new_status}")
    if new_status == order.status:
        return
    if new_status not in SALES_TRANSITIONS.get(order.status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot move sales order from '{order.status}' to '{new_status}'",
        )


def confirm_order(db: Session, order: SalesOrder) -> None:
    """Confirm a pending order: validate stock, then deduct exactly once."""
    if order.status != "pending":
        raise HTTPException(status_code=400, detail="Only pending orders can be confirmed")

    # Validate stock before mutating anything.
    for item in order.items:
        product = db.get(Product, item.product_id)
        if product is None or product.quantity < item.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for '{product.name if product else item.product_id}'",
            )

    # Deduct exactly once (guard against duplicate confirmations).
    already_deducted = _has_movement(db, order.id, "sale_confirmed")
    if not already_deducted:
        for item in order.items:
            product = db.get(Product, item.product_id)
            record_movement(
                db,
                product,
                "sale_confirmed",
                -item.quantity,
                ref_type="sales_order",
                ref_id=order.id,
                description=f"Sales {order.order_number} confirmation: -{item.quantity} units",
            )
            publish_event(
                db,
                "inventory.stock_deducted",
                aggregate_type="product",
                aggregate_id=str(product.id),
                payload={"product_id": product.id, "quantity": item.quantity, "ref": "sales_order", "ref_id": order.id},
            )
            maybe_publish_low_stock(db, product)

    order.status = "confirmed"
    publish_event(
        db,
        "sales.order_confirmed",
        aggregate_type="sales_order",
        aggregate_id=str(order.id),
        payload={
            "order_id": order.id,
            "order_number": order.order_number,
            "customer_id": order.customer_id,
            "total_amount": order.total_amount,
        },
    )


def fulfil_order(db: Session, order: SalesOrder) -> None:
    """Mark a confirmed order fulfilled. Never touches stock."""
    if order.status != "confirmed":
        raise HTTPException(status_code=400, detail="Only confirmed orders can be fulfilled")
    order.status = "fulfilled"
    publish_event(
        db,
        "sales.order_fulfilled",
        aggregate_type="sales_order",
        aggregate_id=str(order.id),
        payload={
            "order_id": order.id,
            "order_number": order.order_number,
            "customer_id": order.customer_id,
        },
    )


def cancel_order(db: Session, order: SalesOrder) -> None:
    """Cancel a pending or confirmed order.

    Stock is restored exactly once (and only) when the order had been
    confirmed, i.e. when stock was previously deducted.
    """
    if order.status in ("fulfilled", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel a '{order.status}' order")

    was_deducted = _has_movement(db, order.id, "sale_confirmed")
    already_restored = _has_movement(db, order.id, "sale_cancelled")
    if was_deducted and not already_restored:
        for item in order.items:
            product = db.get(Product, item.product_id)
            record_movement(
                db,
                product,
                "sale_cancelled",
                item.quantity,
                ref_type="sales_order",
                ref_id=order.id,
                description=f"Sales {order.order_number} cancelled: +{item.quantity} units restored",
            )
            publish_event(
                db,
                "inventory.stock_restored",
                aggregate_type="product",
                aggregate_id=str(product.id),
                payload={"product_id": product.id, "quantity": item.quantity, "ref": "sales_order", "ref_id": order.id},
            )
            maybe_publish_low_stock(db, product)

    order.status = "cancelled"
    publish_event(
        db,
        "sales.order_cancelled",
        aggregate_type="sales_order",
        aggregate_id=str(order.id),
        payload={
            "order_id": order.id,
            "order_number": order.order_number,
            "customer_id": order.customer_id,
        },
    )


def build_order_from_data(db: Session, customer_id: int, items: list[dict]) -> tuple[SalesOrder, list[SalesOrderItem]]:
    """Create (without committing) a sales order, resolving prices server-side."""
    order = SalesOrder(customer_id=customer_id, status="pending", total_amount=0.0)
    db.add(order)
    db.flush()

    order_items: list[SalesOrderItem] = []
    total = 0.0
    for entry in items:
        product = db.get(Product, entry["product_id"])
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        quantity = entry["quantity"]
        if quantity <= 0:
            raise HTTPException(status_code=400, detail="Item quantity must be greater than zero")
        line_total = product.unit_price * quantity
        total += line_total
        item = SalesOrderItem(
            order_id=order.id,
            product_id=product.id,
            quantity=quantity,
            unit_price=product.unit_price,
            line_total=line_total,
        )
        db.add(item)
        order_items.append(item)

    order.total_amount = total
    return order, order_items
