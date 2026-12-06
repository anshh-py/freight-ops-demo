from datetime import datetime

from pydantic import BaseModel

from app.schemas.activity import ActivityRead


class CategorySummary(BaseModel):
    category: str
    product_count: int
    inventory_value: float


class SalesSummary(BaseModel):
    count: int
    total_revenue: float


class DashboardMetrics(BaseModel):
    total_customers: int
    total_products: int
    total_inventory_value: float
    low_stock_products: int
    total_sales_orders: int
    total_sales_revenue: float
    total_purchase_orders: int
    pending_purchase_orders: int
    pending_follow_ups: int
    overdue_follow_ups: int
    category_summary: list[CategorySummary]
    sales_by_status: dict[str, int]
    monthly_sales: list[dict]
    recent_activity: list[ActivityRead]
    recent_sales: list[dict]
    recent_purchase_orders: list[dict]
