// Milestone 3 shared constants and tone helpers for the automation UI.

export const EVENT_TYPES = [
  'sales.order_created',
  'sales.order_confirmed',
  'sales.order_fulfilled',
  'sales.order_cancelled',
  'procurement.purchase_order_created',
  'procurement.purchase_order_ordered',
  'procurement.purchase_order_partially_received',
  'procurement.purchase_order_received',
  'inventory.stock_received',
  'inventory.stock_deducted',
  'inventory.stock_restored',
  'inventory.low_stock_detected',
  'followup.created',
  'followup.completed',
] as const;

export const EVENT_STATUSES = ['pending', 'processing', 'processed', 'failed', 'retrying'] as const;

export const NOTIFICATION_CATEGORIES = ['sales', 'procurement', 'inventory', 'followup', 'system'] as const;

export function eventStatusTone(status: string): 'slate' | 'green' | 'amber' | 'red' | 'blue' {
  switch (status) {
    case 'processed':
      return 'green';
    case 'pending':
      return 'amber';
    case 'processing':
      return 'blue';
    case 'retrying':
      return 'amber';
    case 'failed':
      return 'red';
    default:
      return 'slate';
  }
}

export function workflowStatusTone(status: string): 'slate' | 'green' | 'amber' | 'red' | 'blue' {
  switch (status) {
    case 'completed':
      return 'green';
    case 'running':
      return 'blue';
    case 'failed':
      return 'red';
    default:
      return 'slate';
  }
}

export function deliveryStatusTone(status: string): 'slate' | 'green' | 'amber' | 'red' | 'blue' {
  switch (status) {
    case 'delivered':
      return 'green';
    case 'pending':
      return 'amber';
    case 'retrying':
      return 'amber';
    case 'failed':
      return 'red';
    default:
      return 'slate';
  }
}

export function categoryTone(category: string): 'slate' | 'green' | 'amber' | 'red' | 'blue' {
  switch (category) {
    case 'sales':
      return 'blue';
    case 'procurement':
      return 'amber';
    case 'inventory':
      return 'green';
    case 'followup':
      return 'slate';
    case 'system':
      return 'red';
    default:
      return 'slate';
  }
}
