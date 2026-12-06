from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.database import Base

# Follow-up statuses used across the CRM flow.
FOLLOW_UP_STATUSES = ["new", "contacted", "follow_up", "closed"]


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), index=True, nullable=False)
    phone = Column(String(30), index=True, nullable=True)
    email = Column(String(120), nullable=True)
    company = Column(String(120), nullable=True)
    city = Column(String(80), index=True, nullable=True)
    state = Column(String(80), nullable=True)
    address = Column(Text, nullable=True)
    follow_up_status = Column(String(20), default="new", index=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
