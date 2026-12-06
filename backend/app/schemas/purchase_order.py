from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PurchaseOrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0)


class PurchaseOrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_order_id: int
    product_id: int
    product_name: str | None = None
    sku: str | None = None
    quantity: int
    unit_price: float
    line_total: float
    received_quantity: int


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    status: str = Field(default="draft", max_length=20)
    notes: str | None = None
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)


class PurchaseOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    po_number: str
    supplier_id: int
    supplier_name: str | None = None
    status: str
    total_amount: float
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    items: list[PurchaseOrderItemRead] = []


class PurchaseOrderStatusUpdate(BaseModel):
    status: str = Field(max_length=20)


class PurchaseReceiveItem(BaseModel):
    item_id: int
    quantity: int = Field(ge=1)


class PurchaseReceiveRequest(BaseModel):
    items: list[PurchaseReceiveItem] = Field(min_length=1)
