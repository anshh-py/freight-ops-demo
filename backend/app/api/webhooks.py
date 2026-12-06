"""Webhook management API (Milestone 3)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.event import EVENT_TYPES
from app.models.webhook import WebhookDelivery, WebhookEndpoint
from app.schemas.webhook import (
    WebhookEndpointCreate,
    WebhookEndpointRead,
    WebhookEndpointUpdate,
)
from app.services.webhooks import (
    InvalidWebhookUrl,
    attempt_delivery,
    generate_secret,
    mask_secret,
    validate_webhook_url,
)

router = APIRouter(
    prefix="/webhooks", tags=["webhooks"], dependencies=[Depends(get_current_user)]
)


def _endpoint_read(e: WebhookEndpoint) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "target_url": e.target_url,
        "subscribed_event_types": e.subscribed_event_types,
        "enabled": e.enabled,
        "secret_masked": mask_secret(e.secret),
        "created_at": e.created_at,
        "updated_at": e.updated_at,
    }


def _delivery_read(d: WebhookDelivery) -> dict:
    return {
        "id": d.id,
        "webhook_endpoint_id": d.webhook_endpoint_id,
        "endpoint_name": d.endpoint.name if d.endpoint else None,
        "event_id": d.event_id,
        "status": d.status,
        "http_status": d.http_status,
        "attempt_count": d.attempt_count,
        "last_attempt_at": d.last_attempt_at,
        "next_retry_at": d.next_retry_at,
        "error": d.error,
    }


@router.get("", response_model=dict)
def list_webhooks(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
):
    total = db.query(WebhookEndpoint).count()
    rows = (
        db.query(WebhookEndpoint)
        .order_by(WebhookEndpoint.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_endpoint_read(e) for e in rows], total, page, page_size)


@router.post("", response_model=WebhookEndpointRead, status_code=201)
def create_webhook(body: WebhookEndpointCreate, db: Annotated[Session, Depends(get_db)]):
    if body.subscribed_event_types:
        invalid = set(body.subscribed_event_types) - set(EVENT_TYPES)
        if invalid:
            raise HTTPException(status_code=400, detail=f"Unknown event types: {sorted(invalid)}")
    try:
        target = validate_webhook_url(body.target_url)
    except InvalidWebhookUrl as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    endpoint = WebhookEndpoint(
        name=body.name,
        target_url=target,
        subscribed_event_types=body.subscribed_event_types or [],
        enabled=True,
        secret=generate_secret(),
    )
    db.add(endpoint)
    db.commit()
    db.refresh(endpoint)
    return _endpoint_read(endpoint)


@router.patch("/{webhook_id}", response_model=WebhookEndpointRead)
def update_webhook(
    webhook_id: int, body: WebhookEndpointUpdate, db: Annotated[Session, Depends(get_db)]
):
    e = db.get(WebhookEndpoint, webhook_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found")
    data = body.model_dump(exclude_unset=True)
    if "target_url" in data and data["target_url"] is not None:
        try:
            data["target_url"] = validate_webhook_url(data["target_url"])
        except InvalidWebhookUrl as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    if "subscribed_event_types" in data and data["subscribed_event_types"] is not None:
        invalid = set(data["subscribed_event_types"]) - set(EVENT_TYPES)
        if invalid:
            raise HTTPException(status_code=400, detail=f"Unknown event types: {sorted(invalid)}")
    for key, value in data.items():
        if value is not None:
            setattr(e, key, value)
    db.commit()
    db.refresh(e)
    return _endpoint_read(e)


@router.get("/{webhook_id}/deliveries", response_model=dict)
def list_deliveries(
    webhook_id: int,
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if db.get(WebhookEndpoint, webhook_id) is None:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found")
    query = db.query(WebhookDelivery).filter(WebhookDelivery.webhook_endpoint_id == webhook_id)
    if status:
        query = query.filter(WebhookDelivery.status == status)
    total = query.count()
    rows = (
        query.order_by(WebhookDelivery.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_delivery_read(d) for d in rows], total, page, page_size)


@router.post("/deliveries/{delivery_id}/retry", response_model=dict)
def retry_delivery(delivery_id: int, db: Annotated[Session, Depends(get_db)]):
    d = db.get(WebhookDelivery, delivery_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Delivery not found")
    if d.status not in ("failed", "retrying"):
        raise HTTPException(status_code=400, detail="Only failed deliveries can be retried")
    d.status = "pending"
    d.next_retry_at = None
    d.http_status = None
    d.error = None
    db.commit()
    # Attempt immediately.
    attempt_delivery(db, d)
    db.refresh(d)
    return _delivery_read(d)
