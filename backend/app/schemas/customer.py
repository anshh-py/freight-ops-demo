from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.customer import FOLLOW_UP_STATUSES


class CustomerBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    address: str | None = None
    follow_up_status: str = Field(default="new")
    notes: str | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        if v is not None and v.strip() and "@" not in v:
            raise ValueError("email must contain '@'")
        return v

    @field_validator("follow_up_status")
    @classmethod
    def validate_follow_up(cls, v: str) -> str:
        if v not in FOLLOW_UP_STATUSES:
            raise ValueError(f"follow_up_status must be one of {FOLLOW_UP_STATUSES}")
        return v


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(CustomerBase):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = None
    company: str | None = None
    city: str | None = None
    state: str | None = None
    address: str | None = None
    follow_up_status: str | None = None
    notes: str | None = None


class CustomerRead(CustomerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
