from sqlalchemy import Column, DateTime, Float, Integer, String
from sqlalchemy.sql import func

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(40), unique=True, index=True, nullable=False)
    name = Column(String(120), index=True, nullable=False)
    category = Column(String(60), index=True, nullable=False)
    # Compatible commercial-vehicle category, e.g. "Truck", "Bus", "Trailer".
    vehicle_type = Column(String(80), nullable=True)
    unit_price = Column(Float, default=0.0, nullable=False)
    quantity = Column(Integer, default=0, nullable=False)
    reorder_threshold = Column(Integer, default=5, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    @property
    def is_low_stock(self) -> bool:
        return self.quantity <= self.reorder_threshold
