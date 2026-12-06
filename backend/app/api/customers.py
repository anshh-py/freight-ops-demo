from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.customer import Customer
from app.models.user import User
from app.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate
from app.services.activity import log_activity

router = APIRouter(prefix="/customers", tags=["customers"], dependencies=[Depends(get_current_user)])


def _get_customer(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.get("", response_model=dict)
def list_customers(
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None),
    follow_up_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(Customer)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Customer.name.ilike(like),
                Customer.company.ilike(like),
                Customer.phone.ilike(like),
                Customer.city.ilike(like),
                Customer.email.ilike(like),
            )
        )
    if follow_up_status:
        query = query.filter(Customer.follow_up_status == follow_up_status)

    total = query.count()
    items = (
        query.order_by(Customer.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    )
    return build_page([CustomerRead.model_validate(c) for c in items], total, page, page_size)


@router.get("/{customer_id}", response_model=CustomerRead)
def get_customer(customer_id: int, db: Annotated[Session, Depends(get_db)]):
    return CustomerRead.model_validate(_get_customer(db, customer_id))


@router.post("", response_model=CustomerRead, status_code=201)
def create_customer(
    body: CustomerCreate, db: Annotated[Session, Depends(get_db)]
):
    customer = Customer(**body.model_dump())
    db.add(customer)
    db.flush()
    log_activity(db, "customer", "created", f"Customer '{customer.name}' created")
    db.commit()
    db.refresh(customer)
    return CustomerRead.model_validate(customer)


@router.put("/{customer_id}", response_model=CustomerRead)
def update_customer(
    customer_id: int, body: CustomerUpdate, db: Annotated[Session, Depends(get_db)]
):
    customer = _get_customer(db, customer_id)
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(customer, key, value)
    log_activity(db, "customer", "updated", f"Customer '{customer.name}' updated")
    db.commit()
    db.refresh(customer)
    return CustomerRead.model_validate(customer)


@router.delete("/{customer_id}", status_code=204)
def delete_customer(customer_id: int, db: Annotated[Session, Depends(get_db)]):
    customer = _get_customer(db, customer_id)
    name = customer.name
    db.delete(customer)
    log_activity(db, "customer", "deleted", f"Customer '{name}' deleted")
    db.commit()
