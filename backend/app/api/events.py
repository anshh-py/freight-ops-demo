"""Events API (Milestone 3): outbox event inspection, retry, and batching."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.event import EVENT_STATUSES, EVENT_TYPES, Event
from app.schemas.event import EventRead
from app.services.event_processor import process_batch

router = APIRouter(prefix="/events", tags=["events"], dependencies=[Depends(get_current_user)])


def _to_read(e: Event) -> dict:
    return {
        "id": e.id,
        "event_id": e.event_id,
        "type": e.type,
        "version": e.version,
        "created_at": e.created_at,
        "aggregate_type": e.aggregate_type,
        "aggregate_id": e.aggregate_id,
        "payload": e.payload,
        "status": e.status,
        "retry_count": e.retry_count,
        "next_retry_at": e.next_retry_at,
        "processed_at": e.processed_at,
        "error": e.error,
    }


@router.get("", response_model=dict)
def list_events(
    db: Annotated[Session, Depends(get_db)],
    event_type: str | None = Query(default=None, alias="type"),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(Event)
    if event_type:
        query = query.filter(Event.type == event_type)
    if status:
        query = query.filter(Event.status == status)
    total = query.count()
    rows = (
        query.order_by(Event.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_to_read(e) for e in rows], total, page, page_size)


@router.get("/stats", response_model=dict)
def event_stats(db: Annotated[Session, Depends(get_db)]):
    from app.models.automation import AutomationWorkflow, WorkflowExecution

    total = db.query(Event).count()
    pending = db.query(Event).filter(Event.status == "pending").count()
    processed = db.query(Event).filter(Event.status == "processed").count()
    failed = db.query(Event).filter(Event.status == "failed").count()
    retrying = db.query(Event).filter(Event.status == "retrying").count()
    active_workflows = db.query(AutomationWorkflow).filter(AutomationWorkflow.enabled.is_(True)).count()
    total_executions = db.query(WorkflowExecution).count()
    failed_executions = db.query(WorkflowExecution).filter(WorkflowExecution.status == "failed").count()
    return {
        "total_events": total,
        "pending_events": pending,
        "processed_events": processed,
        "failed_events": failed,
        "retrying_events": retrying,
        "active_workflows": active_workflows,
        "total_workflow_executions": total_executions,
        "failed_workflow_executions": failed_executions,
    }


@router.get("/{event_id}", response_model=EventRead)
def get_event(event_id: int, db: Annotated[Session, Depends(get_db)]):
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return _to_read(e)


@router.post("/{event_id}/retry", response_model=EventRead)
def retry_event(event_id: int, db: Annotated[Session, Depends(get_db)]):
    """Reset a failed/retrying event so it is processed again."""
    e = db.get(Event, event_id)
    if e is None:
        raise HTTPException(status_code=404, detail="Event not found")
    if e.status not in ("failed", "retrying"):
        raise HTTPException(status_code=400, detail="Only failed or retrying events can be retried")
    e.status = "pending"
    e.next_retry_at = None
    e.locked_at = None
    db.commit()
    db.refresh(e)
    return _to_read(e)


@router.post("/process-batch", response_model=dict)
def trigger_batch(
    limit: int | None = Query(default=None, ge=1, le=200),
    db: Annotated[Session, Depends(get_db)] = None,
):
    """Manually run one bounded processing batch (handy for the demo UI)."""
    return process_batch(db, limit)
