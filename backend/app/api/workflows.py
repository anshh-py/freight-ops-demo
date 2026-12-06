"""Automation workflow API (Milestone 3)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.automation import AutomationWorkflow, WorkflowExecution, WorkflowExecutionStep
from app.schemas.automation import WorkflowEnableUpdate, WorkflowRead

router = APIRouter(
    prefix="/workflows", tags=["workflows"], dependencies=[Depends(get_current_user)]
)


def _wf_read(w: AutomationWorkflow) -> dict:
    return {
        "id": w.id,
        "name": w.name,
        "description": w.description,
        "trigger_event_type": w.trigger_event_type,
        "enabled": w.enabled,
        "config": w.config,
        "created_at": w.created_at,
        "updated_at": w.updated_at,
    }


def _exec_read(x: WorkflowExecution) -> dict:
    return {
        "id": x.id,
        "workflow_id": x.workflow_id,
        "workflow_name": x.workflow.name if x.workflow else None,
        "event_id": x.event_id,
        "status": x.status,
        "started_at": x.started_at,
        "completed_at": x.completed_at,
        "error": x.error,
    }


def _step_read(s: WorkflowExecutionStep) -> dict:
    return {
        "id": s.id,
        "execution_id": s.execution_id,
        "step_name": s.step_name,
        "step_type": s.step_type,
        "status": s.status,
        "input_summary": s.input_summary,
        "output_summary": s.output_summary,
        "started_at": s.started_at,
        "completed_at": s.completed_at,
        "error": s.error,
    }


@router.get("", response_model=dict)
def list_workflows(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
):
    total = db.query(AutomationWorkflow).count()
    rows = (
        db.query(AutomationWorkflow)
        .order_by(AutomationWorkflow.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_wf_read(w) for w in rows], total, page, page_size)


@router.get("/{workflow_id}", response_model=WorkflowRead)
def get_workflow(workflow_id: int, db: Annotated[Session, Depends(get_db)]):
    w = db.get(AutomationWorkflow, workflow_id)
    if w is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return _wf_read(w)


@router.patch("/{workflow_id}", response_model=WorkflowRead)
def update_workflow(
    workflow_id: int, body: WorkflowEnableUpdate, db: Annotated[Session, Depends(get_db)]
):
    w = db.get(AutomationWorkflow, workflow_id)
    if w is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    w.enabled = body.enabled
    db.commit()
    db.refresh(w)
    return _wf_read(w)


@router.get("/{workflow_id}/executions", response_model=dict)
def list_workflow_executions(
    workflow_id: int,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if db.get(AutomationWorkflow, workflow_id) is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    query = db.query(WorkflowExecution).filter(WorkflowExecution.workflow_id == workflow_id)
    total = query.count()
    rows = (
        query.order_by(WorkflowExecution.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return build_page([_exec_read(x) for x in rows], total, page, page_size)


@router.get("/executions/{execution_id}", response_model=dict)
def get_execution(execution_id: int, db: Annotated[Session, Depends(get_db)]):
    x = db.get(WorkflowExecution, execution_id)
    if x is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    steps = db.query(WorkflowExecutionStep).filter(WorkflowExecutionStep.execution_id == x.id).all()
    return {**_exec_read(x), "steps": [_step_read(s) for s in steps]}
