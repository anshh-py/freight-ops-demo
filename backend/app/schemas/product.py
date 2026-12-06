from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    sku: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60)
    vehicle_type: str | None = Field(default=None, max_length=80)
    unit_price: float = Field(ge=0)
    quantity: int = Field(ge=0)
    reorder_threshold: int = Field(ge=0)


class ProductCreate(ProductBase):
    pass


class ProductUpdate(ProductBase):
    sku: str | None = Field(default=None, min_length=2, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    category: str | None = Field(default=None, min_length=2, max_length=60)
    vehicle_type: str | None = Field(default=None, max_length=80)
    unit_price: float | None = Field(default=None, ge=0)
    quantity: int | None = Field(default=None, ge=0)
    reorder_threshold: int | None = Field(default=None, ge=0)


class ProductRead(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_low_stock: bool
    created_at: datetime
    updated_at: datetime
