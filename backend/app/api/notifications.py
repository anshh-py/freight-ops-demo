"""Notification center API (Milestone 3)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.notification import NOTIFICATION_CATEGORIES, Notification
from app.schemas.notification import NotificationRead

router = APIRouter(
    prefix="/notifications", tags=["notifications"], dependencies=[Depends(get_current_user)]
)


def _to_read(n: Notification) -> dict:
    return {
        "id": n.id,
        "title": n.title,
        "message": n.message,
        "category": n.category,
        "related_entity_type": n.related_entity_type,
        "related_entity_id": n.related_entity_id,
        "is_read": n.is_read,
        "created_at": n.created_at,
    }


@router.get("", response_model=dict)
def list_notifications(
    db: Annotated[Session, Depends(get_db)],
    category: str | None = Query(default=None),
    read: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if category and category not in NOTIFICATION_CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid notification category")
    query = db.query(Notification)
    if category:
        query = query.filter(Notification.category == category)
    if read is not None:
        query = query.filter(Notification.is_read == read)
    total = query.count()
    rows = (
        query.order_by(Notification.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_to_read(n) for n in rows], total, page, page_size)


@router.get("/unread-count", response_model=dict)
def unread_count(db: Annotated[Session, Depends(get_db)]):
    count = db.query(Notification).filter(Notification.is_read.is_(False)).count()
    return {"count": count}


@router.get("/{notification_id}", response_model=NotificationRead)
def get_notification(notification_id: int, db: Annotated[Session, Depends(get_db)]):
    n = db.get(Notification, notification_id)
    if n is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return _to_read(n)


@router.patch("/{notification_id}", response_model=NotificationRead)
def mark_notification_read(notification_id: int, db: Annotated[Session, Depends(get_db)]):
    n = db.get(Notification, notification_id)
    if n is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    db.refresh(n)
    return _to_read(n)


@router.post("/read-all", response_model=dict)
def mark_all_read(db: Annotated[Session, Depends(get_db)]):
    result = db.query(Notification).filter(Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"updated": result}
