"""Webhook endpoint and delivery models (Milestone 3)."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base

WEBHOOK_DELIVERY_STATUSES = ("pending", "delivered", "failed", "retrying")


class WebhookEndpoint(Base):
    __tablename__ = "webhook_endpoints"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    target_url = Column(String(2048), nullable=False)
    # List of subscribed event type strings.
    subscribed_event_types = Column(JSON, default=list, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    # Secret used for HMAC-SHA256 signing. Never exposed via the API.
    secret = Column(String(200), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    deliveries = relationship(
        "WebhookDelivery", back_populates="endpoint", cascade="all, delete-orphan"
    )


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("webhook_endpoint_id", "event_id", name="uq_delivery_endpoint_event"),
        Index("ix_webhook_deliveries_endpoint_status", "webhook_endpoint_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    webhook_endpoint_id = Column(
        Integer, ForeignKey("webhook_endpoints.id"), nullable=False, index=True
    )
    event_id = Column(String(36), nullable=False, index=True)
    status = Column(String(20), default="pending", index=True, nullable=False)
    http_status = Column(Integer, nullable=True)
    attempt_count = Column(Integer, default=0, nullable=False)
    last_attempt_at = Column(DateTime(timezone=True), nullable=True)
    next_retry_at = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)

    endpoint = relationship("WebhookEndpoint", back_populates="deliveries")
