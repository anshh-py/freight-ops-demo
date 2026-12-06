from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base

INVENTORY_MOVEMENT_TYPES = [
    "purchase_received",
    "sale_confirmed",
    "sale_cancelled",
    "manual_adjustment",
]


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    movement_type = Column(String(30), index=True, nullable=False)
    quantity_change = Column(Integer, default=0, nullable=False)
    previous_quantity = Column(Integer, default=0, nullable=False)
    new_quantity = Column(Integer, default=0, nullable=False)
    ref_type = Column(String(30), nullable=True)
    ref_id = Column(Integer, nullable=True, index=True)
    description = Column(String(300), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True, nullable=False)

    product = relationship("Product", lazy="joined")
