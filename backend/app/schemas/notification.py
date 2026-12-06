from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.notification import NOTIFICATION_CATEGORIES


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    message: str | None = None
    category: str
    related_entity_type: str | None = None
    related_entity_id: int | None = None
    is_read: bool
    created_at: datetime


class NotificationMarkRead(BaseModel):
    is_read: bool = True
