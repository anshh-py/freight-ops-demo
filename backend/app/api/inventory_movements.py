from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.inventory_movement import InventoryMovement
from app.schemas.inventory_movement import InventoryMovementRead

router = APIRouter(
    prefix="/inventory/movements", tags=["inventory"], dependencies=[Depends(get_current_user)]
)


def _to_read(m: InventoryMovement) -> InventoryMovementRead:
    return InventoryMovementRead(
        id=m.id,
        product_id=m.product_id,
        product_name=m.product.name if m.product else None,
        sku=m.product.sku if m.product else None,
        movement_type=m.movement_type,
        quantity_change=m.quantity_change,
        previous_quantity=m.previous_quantity,
        new_quantity=m.new_quantity,
        ref_type=m.ref_type,
        ref_id=m.ref_id,
        description=m.description,
        created_at=m.created_at,
    )


@router.get("", response_model=dict)
def list_movements(
    db: Annotated[Session, Depends(get_db)],
    movement_type: str | None = Query(default=None),
    product_id: int | None = Query(default=None),
    ref_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(InventoryMovement)
    if movement_type:
        query = query.filter(InventoryMovement.movement_type == movement_type)
    if product_id:
        query = query.filter(InventoryMovement.product_id == product_id)
    if ref_type:
        query = query.filter(InventoryMovement.ref_type == ref_type)

    total = query.count()
    rows = (
        query.order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_to_read(m) for m in rows], total, page, page_size)
