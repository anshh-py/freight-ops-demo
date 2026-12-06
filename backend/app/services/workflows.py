"""Lightweight configurable workflow engine (Milestone 3).

Workflows map a trigger event type to an ordered list of steps. Step types
are restricted to a fixed, safe set (create_followup, create_notification,
log_activity, evaluate_condition). No arbitrary code execution is supported;
workflow definitions are validated against an explicit schema.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.automation import (
    AutomationWorkflow,
    WorkflowExecution,
    WorkflowExecutionStep,
)
from app.models.event import Event
from app.models.follow_up import FollowUp
from app.models.notification import Notification
from app.services.activity import log_activity
from app.services.notifications import create_notification

# Supported step types and their required/optional params.
STEP_SCHEMA: dict[str, dict[str, list[str]]] = {
    "create_followup": {
        "required": ["title"],
        "optional": ["description", "scheduled_days", "customer_id_ref"],
    },
    "create_notification": {
        "required": ["title"],
        "optional": ["message", "category", "entity_type_ref", "entity_id_ref", "low_stock_product"],
    },
    "log_activity": {
        "required": ["entity_type", "action", "description"],
        "optional": [],
    },
    "evaluate_condition": {
        "required": ["field", "op", "value"],
        "optional": [],
    },
}

CONDITION_OPS = {"eq", "ne", "gt", "gte", "lt", "lte"}


class WorkflowError(Exception):
    """Raised when a workflow execution fails. Carries a human-readable message."""


def _interpolate(text: str, ctx: dict[str, Any]) -> str:
    if not text:
        return text
    out = text
    for key, value in ctx.items():
        out = out.replace("{" + key + "}", str(value))
    return out


def validate_workflow_config(config: Any) -> None:
    """Validate a workflow step definition list against the explicit schema."""
    if not isinstance(config, list):
        raise ValueError("Workflow config must be a list of step definitions")
    for step in config:
        if not isinstance(step, dict):
            raise ValueError("Each step definition must be an object")
        step_type = step.get("step_type")
        if step_type not in STEP_SCHEMA:
            raise ValueError(f"Unsupported step type: {step_type}")
        params = step.get("params") or {}
        schema = STEP_SCHEMA[step_type]
        for req in schema["required"]:
            if req not in params:
                raise ValueError(f"Step of type '{step_type}' requires param '{req}'")
        if step_type == "evaluate_condition":
            if params["op"] not in CONDITION_OPS:
                raise ValueError(f"Unsupported condition operator: {params['op']}")


def _build_context(event: Event) -> dict[str, Any]:
    ctx: dict[str, Any] = dict(event.payload or {})
    ctx.setdefault("event_type", event.type)
    ctx.setdefault("event_id", event.event_id)
    ctx.setdefault("aggregate_type", event.aggregate_type)
    ctx.setdefault("aggregate_id", event.aggregate_id)
    return ctx


def _evaluate_condition(params: dict[str, Any], ctx: dict[str, Any]) -> bool:
    field = params["field"]
    op = params["op"]
    target = params["value"]
    actual = ctx.get(field)
    if op == "eq":
        return actual == target
    if op == "ne":
        return actual != target
    if op == "gt":
        return actual is not None and actual > target
    if op == "gte":
        return actual is not None and actual >= target
    if op == "lt":
        return actual is not None and actual < target
    if op == "lte":
        return actual is not None and actual <= target
    return False


def _step_create_followup(db: Session, event: Event, params: dict[str, Any], ctx: dict[str, Any]) -> str:
    customer_id_ref = params.get("customer_id_ref", "customer_id")
    customer_id = ctx.get(customer_id_ref)
    if not customer_id:
        raise WorkflowError(f"Follow-up step could not resolve customer from '{customer_id_ref}'")

    title = _interpolate(params["title"], ctx)
    description = _interpolate(params.get("description", ""), ctx)
    scheduled_days = int(params.get("scheduled_days", 3))
    scheduled_date = date.today() + timedelta(days=scheduled_days)
    marker = f"[workflow follow-up]"

    # Idempotency: do not create a duplicate follow-up for the same event.
    existing = (
        db.query(FollowUp)
        .filter(
            FollowUp.customer_id == customer_id,
            FollowUp.title == title,
            FollowUp.scheduled_date == scheduled_date,
        )
        .first()
    )
    if existing is not None:
        return f"follow-up already exists (id {existing.id})"

    if description:
        description = f"{description} {marker}"
    else:
        description = marker

    fu = FollowUp(
        customer_id=customer_id,
        title=title[:120],
        description=description[:300],
        scheduled_date=scheduled_date,
        status="pending",
    )
    db.add(fu)
    db.flush()
    return f"created follow-up id {fu.id} for customer {customer_id}"


def _step_create_notification(db: Session, event: Event, params: dict[str, Any], ctx: dict[str, Any]) -> str:
    title = _interpolate(params["title"], ctx)
    message = _interpolate(params.get("message", ""), ctx)
    category = params.get("category", "system")
    entity_type_ref = params.get("entity_type_ref", "aggregate_type")
    entity_id_ref = params.get("entity_id_ref", "aggregate_id")
    entity_type = ctx.get(entity_type_ref)
    entity_id = ctx.get(entity_id_ref)

    # Special-case low-stock alerts: only one *unread* alert per product at a
    # time. Once read (or stock recovers and a later event fires) a new alert
    # may be created. This satisfies "avoid repeated alerts until recovery".
    low_stock_product = params.get("low_stock_product")
    if low_stock_product:
        product_id = ctx.get(low_stock_product)
        if product_id is not None:
            existing_unread = (
                db.query(Notification)
                .filter(
                    Notification.is_read.is_(False),
                    Notification.related_entity_type == "product",
                    Notification.related_entity_id == product_id,
                    Notification.title == title[:160],
                )
                .first()
            )
            if existing_unread is not None:
                return f"low-stock alert already active for product {product_id}"

    dedupe_key = f"wf:event:{event.event_id}:notif:{title[:40]}"
    n = create_notification(
        db,
        title=title,
        message=message,
        category=category,
        related_entity_type=entity_type,
        related_entity_id=int(entity_id) if entity_id is not None and str(entity_id).isdigit() else None,
        dedupe_key=dedupe_key,
    )
    return f"notification id {n.id}"


def _step_log_activity(db: Session, event: Event, params: dict[str, Any], ctx: dict[str, Any]) -> str:
    description = _interpolate(params["description"], ctx)
    log_activity(db, params["entity_type"], params["action"], description)
    return "activity logged"


def _run_step(db: Session, execution: WorkflowExecution, step_def: dict[str, Any], event: Event) -> WorkflowExecutionStep:
    step_type = step_def["step_type"]
    params = step_def.get("params") or {}
    ctx = _build_context(event)

    step = WorkflowExecutionStep(
        execution_id=execution.id,
        step_name=step_def.get("step_name", step_type),
        step_type=step_type,
        status="running",
        input_summary=str({k: params.get(k) for k in params if k in ("title", "field", "op", "entity_type", "action")}),
        started_at=datetime.now(timezone.utc),
    )
    db.add(step)
    db.flush()

    try:
        if step_type == "create_followup":
            output = _step_create_followup(db, event, params, ctx)
        elif step_type == "create_notification":
            output = _step_create_notification(db, event, params, ctx)
        elif step_type == "log_activity":
            output = _step_log_activity(db, event, params, ctx)
        elif step_type == "evaluate_condition":
            result = _evaluate_condition(params, ctx)
            output = f"condition {'true' if result else 'false'}"
        else:
            raise WorkflowError(f"Unsupported step type: {step_type}")

        step.status = "succeeded"
        step.output_summary = output
        step.completed_at = datetime.now(timezone.utc)
        return step
    except WorkflowError as exc:
        step.status = "failed"
        step.error = str(exc)
        step.completed_at = datetime.now(timezone.utc)
        raise
    except Exception as exc:  # noqa: BLE001
        step.status = "failed"
        step.error = f"{type(exc).__name__}: {exc}"
        step.completed_at = datetime.now(timezone.utc)
        raise WorkflowError(f"Step '{step_type}' failed: {exc}") from exc


def get_or_create_execution(
    db: Session, workflow: AutomationWorkflow, event: Event
) -> WorkflowExecution:
    execution = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.workflow_id == workflow.id,
            WorkflowExecution.event_id == event.event_id,
        )
        .first()
    )
    if execution is None:
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            event_id=event.event_id,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        db.add(execution)
        db.flush()
    return execution


def run_workflow(db: Session, workflow: AutomationWorkflow, event: Event) -> WorkflowExecution:
    """Execute one workflow for a triggering event. Idempotent per event."""
    execution = get_or_create_execution(db, workflow, event)
    if execution.status == "succeeded":
        return execution

    # Reset any prior failed child steps before re-running.
    execution.status = "running"
    execution.error = None
    execution.started_at = datetime.now(timezone.utc)
    execution.completed_at = None

    try:
        for step_def in workflow.config or []:
            _run_step(db, execution, step_def, event)
        execution.status = "succeeded"
        execution.completed_at = datetime.now(timezone.utc)
        return execution
    except WorkflowError as exc:
        execution.status = "failed"
        execution.error = str(exc)
        execution.completed_at = datetime.now(timezone.utc)
        raise
