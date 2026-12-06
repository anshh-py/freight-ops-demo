import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Boxes,
  CalendarClock,
  ClipboardList,
  IndianRupee,
  RefreshCw,
  Users,
} from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { ActivityItem, DashboardMetrics } from '../types';
import { EmptyState, ErrorState, Spinner } from '../components/primitives';
import { formatCurrency, formatDateTime } from '../lib/format';

function StatCard({
  icon,
  label,
  value,
  sub,
  to,
  tone = 'brand',
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub?: string;
  to?: string;
  tone?: 'brand' | 'green' | 'amber' | 'red' | 'slate' | 'blue';
}) {
  const tones: Record<string, string> = {
    brand: 'bg-brand-50 text-brand-600',
    green: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    red: 'bg-red-50 text-red-600',
    slate: 'bg-slate-100 text-slate-600',
    blue: 'bg-brand-50 text-brand-600',
  };
  const inner = (
    <div className="card p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
          <p className="mt-2 text-2xl font-bold text-slate-800">{value}</p>
          {sub && <p className="mt-1 text-xs text-slate-500">{sub}</p>}
        </div>
        <div className={`flex h-11 w-11 items-center justify-center rounded-lg ${tones[tone]}`}>
          {icon}
        </div>
      </div>
    </div>
  );
  return to ? <Link to={to}>{inner}</Link> : inner;
}

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<DashboardMetrics>('/dashboard/metrics');
      setMetrics(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <Spinner label="Loading dashboard…" />;
  if (error || !metrics) return <ErrorState message={error ?? 'No data'} onRetry={load} />;

  const maxCategoryValue = Math.max(1, ...metrics.category_summary.map((c) => c.inventory_value));
  const maxMonthlyRevenue = Math.max(1, ...metrics.monthly_sales.map((m) => m.revenue));

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">Overview of the FleetParts demo operations.</p>
        </div>
        <button type="button" className="btn-secondary" onClick={load}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard
          to="/customers"
          icon={<Users className="h-5 w-5" />}
          label="Total customers"
          value={String(metrics.total_customers)}
        />
        <StatCard
          to="/products"
          icon={<Boxes className="h-5 w-5" />}
          label="Total products"
          value={String(metrics.total_products)}
        />
        <StatCard
          icon={<IndianRupee className="h-5 w-5" />}
          label="Inventory value"
          value={formatCurrency(metrics.total_inventory_value)}
          tone="green"
        />
        <StatCard
          to="/products?low_stock=1"
          icon={<AlertTriangle className="h-5 w-5" />}
          label="Low-stock products"
          value={String(metrics.low_stock_products)}
          tone="red"
        />
        <StatCard
          to="/sales"
          icon={<Boxes className="h-5 w-5" />}
          label="Sales orders"
          value={String(metrics.total_sales_orders)}
          tone="slate"
        />
        <StatCard
          icon={<IndianRupee className="h-5 w-5" />}
          label="Sales revenue"
          value={formatCurrency(metrics.total_sales_revenue)}
          tone="amber"
        />
        <StatCard
          to="/purchase-orders"
          icon={<ClipboardList className="h-5 w-5" />}
          label="Purchase orders"
          value={String(metrics.total_purchase_orders)}
          tone="blue"
        />
        <StatCard
          to="/purchase-orders"
          icon={<Boxes className="h-5 w-5" />}
          label="Pending purchase orders"
          value={String(metrics.pending_purchase_orders)}
          tone="slate"
        />
        <StatCard
          to="/follow-ups?status=pending"
          icon={<CalendarClock className="h-5 w-5" />}
          label="Pending follow-ups"
          value={String(metrics.pending_follow_ups)}
          tone="green"
        />
        <StatCard
          to="/follow-ups?overdue=1"
          icon={<CalendarClock className="h-5 w-5" />}
          label="Overdue follow-ups"
          value={String(metrics.overdue_follow_ups)}
          tone="red"
        />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Inventory by category */}
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-700">Inventory value by category</h2>
          {metrics.category_summary.length === 0 ? (
            <EmptyState title="No inventory data" description="Add products to see category breakdown." />
          ) : (
            <div className="mt-4 space-y-3">
              {metrics.category_summary.map((c) => (
                <div key={c.category}>
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-slate-600">{c.category}</span>
                    <span className="text-slate-500">{formatCurrency(c.inventory_value)}</span>
                  </div>
                  <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-brand-500"
                      style={{ width: `${(c.inventory_value / maxCategoryValue) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Monthly sales */}
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-700">Monthly sales revenue</h2>
          {metrics.monthly_sales.length === 0 ? (
            <EmptyState title="No sales data" description="Sales summaries will appear here." />
          ) : (
            <div className="mt-4 flex h-40 items-end gap-3">
              {metrics.monthly_sales.map((m) => (
                <div key={m.month} className="flex flex-1 flex-col items-center gap-1">
                  <span className="text-[10px] text-slate-500">
                    {formatCurrency(m.revenue)}
                  </span>
                  <div
                    className="w-full rounded-t-md bg-brand-500"
                    style={{ height: `${Math.max(4, (m.revenue / maxMonthlyRevenue) * 120)}px` }}
                    title={`${m.month}: ${formatCurrency(m.revenue)}`}
                  />
                  <span className="text-[10px] text-slate-400">{m.month}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Sales by status + recent activity */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-700">Sales by status</h2>
          {Object.keys(metrics.sales_by_status).length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No sales recorded yet.</p>
          ) : (
            <div className="mt-4 flex flex-wrap gap-3">
              {Object.entries(metrics.sales_by_status).map(([status, count]) => (
                <div key={status} className="rounded-lg border border-slate-200 px-4 py-3">
                  <p className="text-xl font-bold text-slate-800">{count}</p>
                  <p className="text-xs capitalize text-slate-500">{status}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Recent activity</h2>
            <Link to="/activity" className="text-xs font-medium text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {metrics.recent_activity.length === 0 ? (
            <EmptyState title="No recent activity" />
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {metrics.recent_activity.map((a: ActivityItem) => (
                <li key={a.id} className="flex items-start gap-3 py-2.5">
                  <div className="mt-0.5 flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
                    <Activity className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm text-slate-700">{a.description}</p>
                    <p className="text-xs text-slate-400">{formatDateTime(a.created_at)}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Recent sales + recent purchase orders */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Recent sales</h2>
            <Link to="/sales" className="text-xs font-medium text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {metrics.recent_sales.length === 0 ? (
            <EmptyState title="No sales recorded" description="New sales orders will appear here." />
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {metrics.recent_sales.map((o) => (
                <li key={o.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0 flex-1">
                    <Link to={`/sales/${o.id}`} className="block truncate font-mono text-xs font-medium text-brand-600 hover:underline">
                      {o.order_number}
                    </Link>
                    <p className="truncate text-xs text-slate-500">{o.customer_name || 'Unknown customer'}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold text-slate-700">{formatCurrency(o.total_amount)}</p>
                    <div className="mt-0.5 flex items-center justify-end gap-2">
                      <span className="text-xs capitalize text-slate-400">{o.status}</span>
                      <span className="text-xs text-slate-400">{formatDateTime(o.created_at)}</span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Recent purchase orders</h2>
            <Link to="/purchase-orders" className="text-xs font-medium text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {metrics.recent_purchase_orders.length === 0 ? (
            <EmptyState title="No purchase orders" description="New purchase orders will appear here." />
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {metrics.recent_purchase_orders.map((o) => (
                <li key={o.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0 flex-1">
                    <Link to={`/purchase-orders/${o.id}`} className="block truncate font-mono text-xs font-medium text-brand-600 hover:underline">
                      {o.po_number}
                    </Link>
                    <p className="truncate text-xs text-slate-500">{o.supplier_name || 'Unknown supplier'}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold text-slate-700">{formatCurrency(o.total_amount)}</p>
                    <div className="mt-0.5 flex items-center justify-end gap-2">
                      <span className="text-xs capitalize text-slate-400">{o.status}</span>
                      <span className="text-xs text-slate-400">{formatDateTime(o.created_at)}</span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
