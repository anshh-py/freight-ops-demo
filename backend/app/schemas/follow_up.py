from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.follow_up import FOLLOW_UP_STATUSES


class FollowUpBase(BaseModel):
    customer_id: int
    title: str = Field(min_length=2, max_length=120)
    description: str | None = None
    scheduled_date: date

    @classmethod
    def _validate_status(cls, v: str) -> str:
        if v not in FOLLOW_UP_STATUSES:
            raise ValueError(f"status must be one of {FOLLOW_UP_STATUSES}")
        return v


class FollowUpCreate(FollowUpBase):
    status: str = Field(default="pending", max_length=20)


class FollowUpUpdate(BaseModel):
    customer_id: int | None = None
    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    scheduled_date: date | None = None


class FollowUpRead(FollowUpBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str | None = None
    status: str
    created_at: datetime
    completed_at: datetime | None = None
    is_overdue: bool = False
