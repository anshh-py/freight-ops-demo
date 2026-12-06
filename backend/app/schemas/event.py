import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.event import EVENT_STATUSES, EVENT_TYPES


class EventCreate(BaseModel):
    """Internal helper to publish events (not exposed as an API payload)."""

    type: str = Field(..., max_length=60)
    aggregate_type: str | None = None
    aggregate_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def _validate_type(cls, v: str) -> str:
        if v not in EVENT_TYPES:
            raise ValueError("type is not a supported event type")
        return v


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    type: str
    version: int
    created_at: datetime
    aggregate_type: str | None = None
    aggregate_id: str | None = None
    payload: dict[str, Any]
    status: str
    retry_count: int
    next_retry_at: datetime | None = None
    processed_at: datetime | None = None
    error: str | None = None
