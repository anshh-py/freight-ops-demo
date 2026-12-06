from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InventoryMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str | None = None
    sku: str | None = None
    movement_type: str
    quantity_change: int
    previous_quantity: int
    new_quantity: int
    ref_type: str | None = None
    ref_id: int | None = None
    description: str
    created_at: datetime
