"""Automation workflow models (Milestone 3)."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base

WORKFLOW_EXECUTION_STATUSES = ("pending", "running", "succeeded", "failed")
WORKFLOW_STEP_STATUSES = ("pending", "running", "succeeded", "failed")

# Supported step types.
WORKFLOW_STEP_TYPES = ("create_followup", "create_notification", "log_activity", "evaluate_condition")


class AutomationWorkflow(Base):
    __tablename__ = "automation_workflows"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    trigger_event_type = Column(String(60), index=True, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    # Ordered list of step definitions. Validated against an explicit schema.
    config = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    executions = relationship(
        "WorkflowExecution", back_populates="workflow", cascade="all, delete-orphan"
    )


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"
    __table_args__ = (UniqueConstraint("workflow_id", "event_id", name="uq_execution_workflow_event"),)

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("automation_workflows.id"), nullable=False, index=True)
    # Reference to the triggering event.
    event_id = Column(String(36), nullable=False, index=True)
    status = Column(String(20), default="pending", index=True, nullable=False)
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)

    workflow = relationship("AutomationWorkflow", back_populates="executions")
    steps = relationship(
        "WorkflowExecutionStep",
        back_populates="execution",
        cascade="all, delete-orphan",
        order_by="WorkflowExecutionStep.id",
    )


class WorkflowExecutionStep(Base):
    __tablename__ = "workflow_execution_steps"

    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(Integer, ForeignKey("workflow_executions.id"), nullable=False, index=True)
    step_name = Column(String(120), nullable=False)
    step_type = Column(String(40), nullable=False)
    status = Column(String(20), default="pending", nullable=False)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)

    execution = relationship("WorkflowExecution", back_populates="steps")
