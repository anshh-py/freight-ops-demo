from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.purchase_order import PurchaseOrder
from app.models.supplier import Supplier
from app.schemas.supplier import SupplierCreate, SupplierRead, SupplierUpdate
from app.services.activity import log_activity

router = APIRouter(prefix="/suppliers", tags=["suppliers"], dependencies=[Depends(get_current_user)])


def _get_supplier(db: Session, supplier_id: int) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return supplier


@router.get("", response_model=dict)
def list_suppliers(
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(Supplier)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Supplier.name.ilike(like),
                Supplier.contact_person.ilike(like),
                Supplier.phone.ilike(like),
                Supplier.city.ilike(like),
                Supplier.email.ilike(like),
            )
        )
    total = query.count()
    items = query.order_by(Supplier.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return build_page([SupplierRead.model_validate(s) for s in items], total, page, page_size)


@router.get("/{supplier_id}", response_model=SupplierRead)
def get_supplier(supplier_id: int, db: Annotated[Session, Depends(get_db)]):
    return SupplierRead.model_validate(_get_supplier(db, supplier_id))


@router.post("", response_model=SupplierRead, status_code=201)
def create_supplier(body: SupplierCreate, db: Annotated[Session, Depends(get_db)]):
    supplier = Supplier(**body.model_dump())
    db.add(supplier)
    db.flush()
    log_activity(db, "supplier", "created", f"Supplier '{supplier.name}' created")
    db.commit()
    db.refresh(supplier)
    return SupplierRead.model_validate(supplier)


@router.put("/{supplier_id}", response_model=SupplierRead)
def update_supplier(
    supplier_id: int, body: SupplierUpdate, db: Annotated[Session, Depends(get_db)]
):
    supplier = _get_supplier(db, supplier_id)
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(supplier, key, value)
    log_activity(db, "supplier", "updated", f"Supplier '{supplier.name}' updated")
    db.commit()
    db.refresh(supplier)
    return SupplierRead.model_validate(supplier)


@router.delete("/{supplier_id}", status_code=204)
def delete_supplier(supplier_id: int, db: Annotated[Session, Depends(get_db)]):
    supplier = _get_supplier(db, supplier_id)
    if db.query(PurchaseOrder).filter(PurchaseOrder.supplier_id == supplier_id).first():
        raise HTTPException(status_code=400, detail="Supplier has purchase orders and cannot be deleted")
    name = supplier.name
    db.delete(supplier)
    log_activity(db, "supplier", "deleted", f"Supplier '{name}' deleted")
    db.commit()
