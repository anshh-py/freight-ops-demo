from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.services.activity import log_activity
from app.services.inventory import record_movement

router = APIRouter(prefix="/products", tags=["products"], dependencies=[Depends(get_current_user)])


def _get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.get("/categories", response_model=list[str])
def list_categories(db: Annotated[Session, Depends(get_db)]):
    rows = db.query(Product.category).distinct().order_by(Product.category.asc()).all()
    return [r[0] for r in rows]


@router.get("", response_model=dict)
def list_products(
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    low_stock: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(Product)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(Product.name.ilike(like), Product.sku.ilike(like), Product.category.ilike(like))
        )
    if category:
        query = query.filter(Product.category == category)
    if low_stock is not None:
        if low_stock:
            query = query.filter(Product.quantity <= Product.reorder_threshold)
        else:
            query = query.filter(Product.quantity > Product.reorder_threshold)

    total = query.count()
    items = (
        query.order_by(Product.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    )
    return build_page([ProductRead.model_validate(p) for p in items], total, page, page_size)


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Annotated[Session, Depends(get_db)]):
    return ProductRead.model_validate(_get_product(db, product_id))


@router.post("", response_model=ProductRead, status_code=201)
def create_product(body: ProductCreate, db: Annotated[Session, Depends(get_db)]):
    existing = db.query(Product).filter(Product.sku == body.sku).first()
    if existing:
        raise HTTPException(status_code=409, detail="A product with this SKU already exists")
    product = Product(**body.model_dump())
    db.add(product)
    db.flush()
    log_activity(db, "product", "created", f"Product '{product.name}' created")
    db.commit()
    db.refresh(product)
    return ProductRead.model_validate(product)


@router.put("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int, body: ProductUpdate, db: Annotated[Session, Depends(get_db)]
):
    product = _get_product(db, product_id)
    data = body.model_dump(exclude_unset=True)
    new_sku = data.get("sku")
    if new_sku and new_sku != product.sku:
        existing = db.query(Product).filter(Product.sku == new_sku).first()
        if existing:
            raise HTTPException(status_code=409, detail="A product with this SKU already exists")
    if "quantity" in data and data["quantity"] != product.quantity:
        # Apply the change through the movement ledger, then avoid re-setting it.
        delta = data["quantity"] - product.quantity
        record_movement(
            db,
            product,
            "manual_adjustment",
            delta,
            description=f"Manual quantity adjustment by {delta:+d} units",
        )
        data.pop("quantity")
    for key, value in data.items():
        setattr(product, key, value)
    log_activity(db, "product", "updated", f"Product '{product.name}' updated")
    db.commit()
    db.refresh(product)
    return ProductRead.model_validate(product)


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: int, db: Annotated[Session, Depends(get_db)]):
    product = _get_product(db, product_id)
    name = product.name
    db.delete(product)
    log_activity(db, "product", "deleted", f"Product '{name}' deleted")
    db.commit()
