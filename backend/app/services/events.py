"""Outbox-style event publishing (Milestone 3).

Business operations publish events by adding an ``Event`` row to the *same*
database session (and therefore the same transaction) as the business data
change. The caller commits once at the end, so a business change and its
events are committed atomically — an event can never be written without its
business change, and a business change can never be committed without its
event (or with a lost event).
"""

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.event import Event
from app.core.config import settings


def new_event_id() -> str:
    return str(uuid.uuid4())


def publish_event(
    db: Session,
    type: str,
    aggregate_type: str | None = None,
    aggregate_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> Event:
    """Create a pending event row in the current transaction.

    Does not commit — the caller commits the business transaction, which
    includes this event. Returns the unsaved ``Event`` instance.
    """
    event = Event(
        event_id=new_event_id(),
        type=type,
        version=settings.EVENT_VERSION,
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id) if aggregate_id is not None else None,
        payload=payload or {},
        status="pending",
        retry_count=0,
    )
    db.add(event)
    return event


def maybe_publish_low_stock(db: Session, product) -> None:
    """Publish a low-stock event if a product is at/below its threshold.

    Idempotency: skips publishing when there is already an unresolved
    low-stock event for the same product, so repeated alerts are not created
    until the stock recovers above the threshold and a new condition arises.
    """
    if product is None:
        return
    if product.quantity > product.reorder_threshold:
        return
    if has_pending_low_stock(db, product.id):
        return
    publish_event(
        db,
        "inventory.low_stock_detected",
        aggregate_type="product",
        aggregate_id=str(product.id),
        payload={
            "product_id": product.id,
            "product_name": product.name,
            "sku": product.sku,
            "current_stock": product.quantity,
            "threshold": product.reorder_threshold,
        },
    )


def has_pending_low_stock(db: Session, product_id: int) -> bool:
    """True if there is an unresolved (not yet processed) low-stock event for a product.

    Used to avoid piling up repeated low-stock events before the previous one
    has been handled and the stock has recovered.
    """
    return (
        db.query(Event)
        .filter(
            Event.type == "inventory.low_stock_detected",
            Event.aggregate_type == "product",
            Event.aggregate_id == str(product_id),
            Event.status.in_(("pending", "processing", "retrying")),
        )
        .first()
        is not None
    )
