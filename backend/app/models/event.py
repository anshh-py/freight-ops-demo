"""Persisted outbox event model (Milestone 3)."""

from sqlalchemy import Column, DateTime, Index, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.database import Base

# Processing statuses for the outbox event.
EVENT_STATUSES = ("pending", "processing", "processed", "failed", "retrying")

# Event types supported by the automation layer.
EVENT_TYPES = (
    "sales.order_created",
    "sales.order_confirmed",
    "sales.order_fulfilled",
    "sales.order_cancelled",
    "procurement.purchase_order_created",
    "procurement.purchase_order_ordered",
    "procurement.purchase_order_partially_received",
    "procurement.purchase_order_received",
    "inventory.stock_received",
    "inventory.stock_deducted",
    "inventory.stock_restored",
    "inventory.low_stock_detected",
    "followup.created",
    "followup.completed",
)

EVENT_VERSION = 1


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        # Common filter path in the event explorer: status + recency.
        Index("ix_events_status_created_at", "status", "created_at"),
        Index("ix_events_type_created_at", "type", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)

    # Unique, externally-addressable event identifier.
    event_id = Column(String(36), unique=True, index=True, nullable=False)

    type = Column(String(60), index=True, nullable=False)
    version = Column(Integer, default=EVENT_VERSION, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )

    aggregate_type = Column(String(40), nullable=True)
    aggregate_id = Column(String(40), nullable=True)

    # Structured JSON payload.
    payload = Column(JSON, default=dict, nullable=False)

    status = Column(String(20), default="pending", index=True, nullable=False)
    retry_count = Column(Integer, default=0, nullable=False)
    next_retry_at = Column(DateTime(timezone=True), nullable=True)
    locked_at = Column(DateTime(timezone=True), nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)
