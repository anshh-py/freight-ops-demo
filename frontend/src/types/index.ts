// Shared TypeScript types mirroring the FastAPI Pydantic schemas.

export interface User {
  id: number;
  username: string;
  full_name: string;
  email: string | null;
  created_at: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Customer {
  id: number;
  name: string;
  phone: string | null;
  email: string | null;
  company: string | null;
  city: string | null;
  state: string | null;
  address: string | null;
  follow_up_status: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface CustomerInput {
  name: string;
  phone?: string | null;
  email?: string | null;
  company?: string | null;
  city?: string | null;
  state?: string | null;
  address?: string | null;
  follow_up_status?: string;
  notes?: string | null;
}

export interface Product {
  id: number;
  sku: string;
  name: string;
  category: string;
  vehicle_type: string | null;
  unit_price: number;
  quantity: number;
  reorder_threshold: number;
  is_low_stock: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProductInput {
  sku: string;
  name: string;
  category: string;
  vehicle_type?: string | null;
  unit_price: number;
  quantity: number;
  reorder_threshold: number;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface CategorySummary {
  category: string;
  product_count: number;
  inventory_value: number;
}

export interface MonthlySales {
  month: string;
  orders: number;
  revenue: number;
}

export interface ActivityItem {
  id: number;
  entity_type: string;
  action: string;
  description: string;
  created_at: string;
}

export interface DashboardMetrics {
  total_customers: number;
  total_products: number;
  total_inventory_value: number;
  low_stock_products: number;
  total_sales_orders: number;
  total_sales_revenue: number;
  total_purchase_orders: number;
  pending_purchase_orders: number;
  pending_follow_ups: number;
  overdue_follow_ups: number;
  category_summary: CategorySummary[];
  sales_by_status: Record<string, number>;
  monthly_sales: MonthlySales[];
  recent_activity: ActivityItem[];
  recent_sales: RecentSalesOrder[];
  recent_purchase_orders: RecentOrderOrder[];
}

export interface RecentSalesOrder {
  id: number;
  order_number: string;
  customer_name: string | null;
  status: string;
  total_amount: number;
  created_at: string;
}

export interface RecentOrderOrder {
  id: number;
  po_number: string;
  supplier_name: string | null;
  status: string;
  total_amount: number;
  created_at: string;
}

export interface Supplier {
  id: number;
  name: string;
  contact_person: string | null;
  phone: string | null;
  email: string | null;
  address: string | null;
  city: string | null;
  state: string | null;
  gstin: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface SupplierInput {
  name: string;
  contact_person?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
  gstin?: string | null;
  notes?: string | null;
}

export interface PurchaseOrderItem {
  id: number;
  purchase_order_id: number;
  product_id: number;
  product_name: string | null;
  sku: string | null;
  quantity: number;
  unit_price: number;
  line_total: number;
  received_quantity: number;
}

export interface PurchaseOrder {
  id: number;
  po_number: string;
  supplier_id: number;
  supplier_name: string | null;
  status: string;
  total_amount: number;
  notes: string | null;
  created_at: string;
  updated_at: string;
  items: PurchaseOrderItem[];
}

export interface PurchaseOrderInputLine {
  product_id: number;
  quantity: number;
  unit_price: number;
}

export interface PurchaseOrderInput {
  supplier_id: number;
  status?: string;
  notes?: string | null;
  items: PurchaseOrderInputLine[];
}

export interface PurchaseReceiveLine {
  item_id: number;
  quantity: number;
}

export interface FollowUp {
  id: number;
  customer_id: number;
  customer_name: string | null;
  title: string;
  description: string | null;
  scheduled_date: string;
  status: string;
  created_at: string;
  completed_at: string | null;
  is_overdue: boolean;
}

export interface FollowUpInput {
  customer_id: number;
  title: string;
  description?: string | null;
  scheduled_date: string;
  status?: string;
}

export interface InventoryMovement {
  id: number;
  product_id: number;
  product_name: string | null;
  sku: string | null;
  movement_type: string;
  quantity_change: number;
  previous_quantity: number;
  new_quantity: number;
  ref_type: string | null;
  ref_id: number | null;
  description: string;
  created_at: string;
}

export interface InventorySummary {
  total_products: number;
  total_units: number;
  total_value: number;
  low_stock_count: number;
  low_stock: Product[];
  categories: { category: string; product_count: number; inventory_value: number }[];
}

export interface SalesOrderItem {
  id: number;
  product_id: number;
  product_name: string | null;
  sku: string | null;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface SalesOrder {
  id: number;
  order_number: string;
  customer_id: number;
  customer_name: string | null;
  status: string;
  total_amount: number;
  created_at: string;
  items: SalesOrderItem[];
}

// --- Milestone 3: event-driven automation & integrations ---

export type EventStatus = 'pending' | 'processing' | 'processed' | 'failed' | 'retrying';

export interface AutomationEvent {
  id: number;
  event_id: string;
  type: string;
  version: number;
  created_at: string;
  aggregate_type: string | null;
  aggregate_id: string | null;
  payload: Record<string, unknown>;
  status: EventStatus;
  retry_count: number;
  next_retry_at: string | null;
  processed_at: string | null;
  error: string | null;
}

export interface AutomationStats {
  total_events: number;
  pending_events: number;
  processed_events: number;
  failed_events: number;
  retrying_events: number;
  active_workflows: number;
  total_workflow_executions: number;
  failed_workflow_executions: number;
}

export interface AutomationWorkflow {
  id: number;
  name: string;
  description: string | null;
  trigger_event_type: string;
  enabled: boolean;
  config: Array<Record<string, unknown>>;
  created_at: string;
  updated_at: string;
}

export interface WorkflowExecution {
  id: number;
  workflow_id: number;
  workflow_name: string | null;
  event_id: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  error: string | null;
}

export interface WorkflowExecutionStep {
  id: number;
  execution_id: number;
  step_name: string;
  step_type: string;
  status: string;
  input_summary: string | null;
  output_summary: string | null;
  started_at: string;
  completed_at: string | null;
  error: string | null;
}

export interface WorkflowExecutionDetail extends WorkflowExecution {
  steps: WorkflowExecutionStep[];
}

export type NotificationCategory = 'sales' | 'procurement' | 'inventory' | 'followup' | 'system';

export interface Notification {
  id: number;
  title: string;
  message: string | null;
  category: NotificationCategory;
  related_entity_type: string | null;
  related_entity_id: number | null;
  is_read: boolean;
  created_at: string;
}

export interface WebhookEndpoint {
  id: number;
  name: string;
  target_url: string;
  subscribed_event_types: string[];
  enabled: boolean;
  secret_masked: string;
  created_at: string;
  updated_at: string;
}

export interface WebhookDelivery {
  id: number;
  webhook_endpoint_id: number;
  endpoint_name: string | null;
  event_id: string;
  status: string;
  http_status: number | null;
  attempt_count: number;
  last_attempt_at: string | null;
  next_retry_at: string | null;
  error: string | null;
}
