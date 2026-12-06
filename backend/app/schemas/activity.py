from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    action: str
    description: str
    created_at: datetime


class ActivityList(BaseModel):
    items: list[ActivityRead]
    total: int
