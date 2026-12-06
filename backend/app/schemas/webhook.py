from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WebhookEndpointCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    target_url: str
    subscribed_event_types: list[str] = Field(default_factory=list)


class WebhookEndpointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    target_url: str | None = None
    subscribed_event_types: list[str] | None = None
    enabled: bool | None = None


class WebhookEndpointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    target_url: str
    subscribed_event_types: list[str]
    enabled: bool
    created_at: datetime
    updated_at: datetime
    # Secret is never exposed. Only a masked hint is returned.
    secret_masked: str = "••••••••"


class WebhookDeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    webhook_endpoint_id: int
    event_id: str
    status: str
    http_status: int | None = None
    attempt_count: int
    last_attempt_at: datetime | None = None
    next_retry_at: datetime | None = None
    error: str | None = None
