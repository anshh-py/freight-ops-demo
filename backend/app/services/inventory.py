"""Inventory movement ledger helpers."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.inventory_movement import InventoryMovement
from app.models.product import Product


def record_movement(
    db: Session,
    product: Product,
    movement_type: str,
    delta: int,
    ref_type: str | None = None,
    ref_id: int | None = None,
    description: str = "",
) -> None:
    """Apply a signed quantity change to a product and append a ledger row.

    Raises 400 if the change would drive stock negative. The caller is
    responsible for committing; if a later step fails and the session is
    closed without commit, all mutations here are rolled back atomically.
    """
    previous = product.quantity
    new_quantity = previous + delta
    if new_quantity < 0:
        raise HTTPException(status_code=400, detail="Insufficient stock for this operation")

    product.quantity = new_quantity
    db.add(
        InventoryMovement(
            product_id=product.id,
            movement_type=movement_type,
            quantity_change=delta,
            previous_quantity=previous,
            new_quantity=new_quantity,
            ref_type=ref_type,
            ref_id=ref_id,
            description=(description or "")[:300],
        )
    )
