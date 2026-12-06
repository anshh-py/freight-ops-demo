from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SalesOrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(ge=1)


class SalesOrderCreate(BaseModel):
    customer_id: int
    items: list[SalesOrderItemCreate] = Field(min_length=1)


class SalesStatusUpdate(BaseModel):
    status: str = Field(max_length=20)


class SalesOrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str | None = None
    sku: str | None = None
    quantity: int
    unit_price: float
    line_total: float


class SalesOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    customer_id: int
    customer_name: str | None = None
    status: str
    total_amount: float
    created_at: datetime
    items: list[SalesOrderItemRead] = []
