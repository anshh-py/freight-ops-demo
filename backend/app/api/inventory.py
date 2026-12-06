from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.product import Product
from app.schemas.product import ProductRead

router = APIRouter(prefix="/inventory", tags=["inventory"], dependencies=[Depends(get_current_user)])


@router.get("/summary", response_model=dict)
def inventory_summary(db: Annotated[Session, Depends(get_db)]):
    total_products = db.query(func.count(Product.id)).scalar() or 0
    total_units = db.query(func.coalesce(func.sum(Product.quantity), 0)).scalar()
    total_value = db.query(
        func.coalesce(func.sum(Product.quantity * Product.unit_price), 0.0)
    ).scalar()

    low_stock = db.query(Product).filter(Product.quantity <= Product.reorder_threshold).all()
    low_stock_list = [ProductRead.model_validate(p) for p in low_stock]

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
    categories = [
        {"category": r[0], "product_count": r[1], "inventory_value": r[2]}
        for r in category_rows
    ]

    return {
        "total_products": total_products,
        "total_units": total_units,
        "total_value": total_value,
        "low_stock_count": len(low_stock_list),
        "low_stock": low_stock_list,
        "categories": categories,
    }
