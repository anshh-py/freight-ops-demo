"""Event processing engine (Milestone 3).

This module turns persisted outbox events into side effects:

- Internal automation workflows (create follow-ups, notifications, activity,
  condition evaluation) via the workflow engine.
- Webhook deliveries to registered external endpoints.

Delivery semantics are **at-least-once**: an event may be handed to a handler
more than once (e.g. after a crash mid-processing). Handlers must therefore be
idempotent. The workflow engine and notification helper already enforce this
via unique execution rows and dedupe keys.

The engine is deliberately run in-process with SQLAlchemy; there is no Kafka /
RabbitMQ / Redis. The polling loop runs in a background asyncio task (or can be
triggered manually via ``POST /events/process-batch``). For a local demo this is
the intended scope.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.automation import AutomationWorkflow
from app.models.event import Event
from app.services.workflows import run_workflow
from app.services.webhooks import ensure_deliveries_for_event


def recover_stale_processing(db: Session) -> int:
    """Reset events stuck in 'processing' longer than the stale threshold.

    A crash can leave an event in 'processing' forever. If its ``locked_at``
    is older than ``PROCESSOR_STALE_SECONDS`` we reclaim it as pending so it
    is processed again (at-least-once guarantees this is safe).
    """
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.PROCESSOR_STALE_SECONDS)
    stale = (
        db.query(Event)
        .filter(Event.status == "processing", Event.locked_at.isnot(None), Event.locked_at < cutoff)
        .all()
    )
    for event in stale:
        event.status = "pending"
        event.locked_at = None
    if stale:
        db.commit()
    return len(stale)


def _claim_batch(db: Session, limit: int) -> list[Event]:
    """Select and lock a bounded batch of events ready for processing."""
    now = datetime.now(timezone.utc)
    events = (
        db.query(Event)
        .filter(
            Event.status.in_(("pending", "retrying")),
            (Event.next_retry_at.is_(None)) | (Event.next_retry_at <= now),
        )
        .order_by(Event.created_at.asc())
        .limit(limit)
        .all()
    )
    for event in events:
        event.status = "processing"
        event.locked_at = now
    if events:
        db.commit()
    return events


def _mark_failed(db: Session, event: Event, error: str) -> None:
    """Apply the retry policy to a failed event.

    If retries remain, the event is scheduled for a later retry using the
    configured backoff schedule. Otherwise it is marked failed permanently.
    """
    event.retry_count += 1
    event.error = (error or "")[:2000]

    retries_left = settings.EVENT_MAX_RETRIES - event.retry_count
    if retries_left > 0:
        # 1-based index into the schedule, clamped to the last entry.
        idx = min(event.retry_count - 1, len(settings.EVENT_RETRY_SCHEDULE) - 1)
        delay = settings.EVENT_RETRY_SCHEDULE[idx]
        event.status = "retrying"
        event.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
    else:
        event.status = "failed"
        event.next_retry_at = None
    event.locked_at = None


def process_event(db: Session, event: Event) -> bool:
    """Run all handlers for one event. Returns True on success.

    A failure in a handler must never roll back the business transaction that
    published the event — that transaction was already committed. Here we only
    mutate the event row itself, so nothing is rolled back on error.
    """
    try:
        # Internal workflows.
        workflows = (
            db.query(AutomationWorkflow)
            .filter(
                AutomationWorkflow.enabled.is_(True),
                AutomationWorkflow.trigger_event_type == event.type,
            )
            .all()
        )
        for workflow in workflows:
            run_workflow(db, workflow, event)

        # External webhook deliveries (same transaction as the event update).
        ensure_deliveries_for_event(db, event)

        event.status = "processed"
        event.processed_at = datetime.now(timezone.utc)
        event.error = None
        event.next_retry_at = None
        event.locked_at = None
        db.commit()
        return True
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _mark_failed(db, event, f"{type(exc).__name__}: {exc}")
        db.commit()
        return False


def process_batch(db: Session, limit: int | None = None) -> dict[str, Any]:
    """Process a bounded batch of ready events. Returns summary counters."""
    limit = limit or settings.PROCESSOR_BATCH_SIZE
    recovered = recover_stale_processing(db)
    batch = _claim_batch(db, limit)

    processed = 0
    failed = 0
    for event in batch:
        ok = process_event(db, event)
        if ok:
            processed += 1
        else:
            failed += 1

    return {
        "claimed": len(batch),
        "processed": processed,
        "failed": failed,
        "recovered_stale": recovered,
    }


# ---------------------------------------------------------------------------
# Background loop
# ---------------------------------------------------------------------------

async def processor_loop() -> None:
    """Poll the event table forever until cancelled. Runs in-process."""
    from app.database import SessionLocal

    while True:
        try:
            db = SessionLocal()
            try:
                process_batch(db)
            finally:
                db.close()
        except Exception:  # noqa: BLE001
            # Never let a transient error kill the background task.
            pass
        await asyncio.sleep(settings.PROCESSOR_POLL_SECONDS)
