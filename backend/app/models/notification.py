"""Notification model (Milestone 3)."""

from sqlalchemy import Boolean, Column, DateTime, Index, Integer, String, Text
from sqlalchemy.sql import func

from app.database import Base

NOTIFICATION_CATEGORIES = ("sales", "procurement", "inventory", "followup", "system")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_read_created", "is_read", "created_at"),
        Index("ix_notifications_category_read", "category", "is_read"),
    )

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=True)
    category = Column(String(20), index=True, nullable=False, default="system")
    related_entity_type = Column(String(40), index=True, nullable=True)
    related_entity_id = Column(Integer, index=True, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    # Unique key used to make notification creation idempotent.
    dedupe_key = Column(String(200), unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True, nullable=False)
