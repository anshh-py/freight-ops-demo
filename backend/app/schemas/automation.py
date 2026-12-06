from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.automation import WORKFLOW_STEP_TYPES


class WorkflowStepOut(BaseModel):
    step_name: str
    step_type: str
    params: dict[str, Any] = Field(default_factory=dict)


class WorkflowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    trigger_event_type: str
    enabled: bool
    config: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime


class WorkflowEnableUpdate(BaseModel):
    enabled: bool


class WorkflowExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_id: int
    workflow_name: str | None = None
    event_id: str
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    error: str | None = None


class WorkflowExecutionStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    execution_id: int
    step_name: str
    step_type: str
    status: str
    input_summary: str | None = None
    output_summary: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    error: str | None = None
