from datetime import date, datetime, timezone

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.customer import Customer
from app.models.follow_up import FOLLOW_UP_STATUSES, FollowUp
from app.schemas.follow_up import FollowUpCreate, FollowUpRead, FollowUpUpdate
from app.services.activity import log_activity
from app.services.events import publish_event

router = APIRouter(prefix="/follow-ups", tags=["follow-ups"], dependencies=[Depends(get_current_user)])


def _to_read(f: FollowUp) -> FollowUpRead:
    today = date.today()
    return FollowUpRead(
        id=f.id,
        customer_id=f.customer_id,
        customer_name=f.customer.name if f.customer else None,
        title=f.title,
        description=f.description,
        scheduled_date=f.scheduled_date,
        status=f.status,
        created_at=f.created_at,
        completed_at=f.completed_at,
        is_overdue=f.status == "pending" and f.scheduled_date < today,
    )


def _get_follow_up(db: Session, follow_up_id: int) -> FollowUp:
    f = db.get(FollowUp, follow_up_id)
    if f is None:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    return f


@router.get("", response_model=dict)
def list_follow_ups(
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    overdue: bool | None = Query(default=None),
    customer_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(FollowUp)
    if status:
        query = query.filter(FollowUp.status == status)
    if customer_id:
        query = query.filter(FollowUp.customer_id == customer_id)
    if overdue:
        query = query.filter(FollowUp.status == "pending", FollowUp.scheduled_date < date.today())

    total = query.count()
    rows = (
        query.order_by(FollowUp.scheduled_date.asc(), FollowUp.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_to_read(f) for f in rows], total, page, page_size)


@router.post("", response_model=FollowUpRead, status_code=201)
def create_follow_up(body: FollowUpCreate, db: Annotated[Session, Depends(get_db)]):
    if db.get(Customer, body.customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    status = body.status if body.status in FOLLOW_UP_STATUSES else "pending"
    f = FollowUp(
        customer_id=body.customer_id,
        title=body.title,
        description=body.description,
        scheduled_date=body.scheduled_date,
        status=status,
        completed_at=datetime.now(timezone.utc) if status == "completed" else None,
    )
    db.add(f)
    db.flush()
    log_activity(db, "follow_up", "created", f"Follow-up '{f.title}' created")
    publish_event(
        db,
        "followup.created",
        aggregate_type="follow_up",
        aggregate_id=str(f.id),
        payload={
            "follow_up_id": f.id,
            "customer_id": f.customer_id,
            "title": f.title,
            "scheduled_date": str(f.scheduled_date),
        },
    )
    db.commit()
    db.refresh(f)
    return _to_read(f)


@router.get("/{follow_up_id}", response_model=FollowUpRead)
def get_follow_up(follow_up_id: int, db: Annotated[Session, Depends(get_db)]):
    return _to_read(_get_follow_up(db, follow_up_id))


@router.put("/{follow_up_id}", response_model=FollowUpRead)
def update_follow_up(
    follow_up_id: int, body: FollowUpUpdate, db: Annotated[Session, Depends(get_db)]
):
    f = _get_follow_up(db, follow_up_id)
    data = body.model_dump(exclude_unset=True)
    if "customer_id" in data and data["customer_id"] is not None:
        if db.get(Customer, data["customer_id"]) is None:
            raise HTTPException(status_code=404, detail="Customer not found")
    for key, value in data.items():
        if value is not None:
            setattr(f, key, value)
    log_activity(db, "follow_up", "updated", f"Follow-up '{f.title}' updated")
    db.commit()
    db.refresh(f)
    return _to_read(f)


@router.post("/{follow_up_id}/complete", response_model=FollowUpRead)
def complete_follow_up(follow_up_id: int, db: Annotated[Session, Depends(get_db)]):
    f = _get_follow_up(db, follow_up_id)
    if f.status == "cancelled":
        raise HTTPException(status_code=400, detail="A cancelled follow-up cannot be completed")
    f.status = "completed"
    f.completed_at = datetime.now(timezone.utc)
    log_activity(db, "follow_up", "completed", f"Follow-up '{f.title}' completed")
    publish_event(
        db,
        "followup.completed",
        aggregate_type="follow_up",
        aggregate_id=str(f.id),
        payload={"follow_up_id": f.id, "customer_id": f.customer_id, "title": f.title},
    )
    db.commit()
    db.refresh(f)
    return _to_read(f)


@router.post("/{follow_up_id}/cancel", response_model=FollowUpRead)
def cancel_follow_up(follow_up_id: int, db: Annotated[Session, Depends(get_db)]):
    f = _get_follow_up(db, follow_up_id)
    if f.status == "completed":
        raise HTTPException(status_code=400, detail="A completed follow-up cannot be cancelled")
    f.status = "cancelled"
    log_activity(db, "follow_up", "cancelled", f"Follow-up '{f.title}' cancelled")
    db.commit()
    db.refresh(f)
    return _to_read(f)
