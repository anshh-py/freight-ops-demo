import { Fragment, useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, ChevronRight, Plus, Truck } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Page, SalesOrder } from '../types';
import { Badge, EmptyState, ErrorState, Spinner } from '../components/primitives';
import { Pagination } from '../components/Pagination';
import { formatCurrency, formatDateTime } from '../lib/format';

function statusTone(status: string): 'slate' | 'green' | 'amber' | 'red' | 'blue' {
  switch (status) {
    case 'completed':
      return 'green';
    case 'pending':
      return 'amber';
    case 'cancelled':
      return 'red';
    default:
      return 'slate';
  }
}

export default function SalesPage() {
  const [orders, setOrders] = useState<Page<SalesOrder> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [expanded, setExpanded] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<Page<SalesOrder>>('/sales', { params: { page } });
      setOrders(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Sales Orders</h1>
          <p className="mt-1 text-sm text-slate-500">Orders created against customers in the demo.</p>
        </div>
        <Link to="/sales/new" className="btn-primary">
          <Plus className="h-4 w-4" /> New sales order
        </Link>
      </div>

      {loading ? (
        <Spinner label="Loading sales orders…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !orders || orders.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Truck className="h-7 w-7" />}
            title="No sales orders yet"
            description="Seed data includes sample orders; new orders appear here once created."
          />
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th w-8"></th>
                    <th className="th">Order</th>
                    <th className="th">Customer</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Total</th>
                    <th className="th">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {orders.items.map((o) => (
                    <Fragment key={o.id}>
                      <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setExpanded(expanded === o.id ? null : o.id)}>
                        <td className="td">
                          {expanded === o.id ? (
                            <ChevronDown className="h-4 w-4 text-slate-400" />
                          ) : (
                            <ChevronRight className="h-4 w-4 text-slate-400" />
                          )}
                        </td>
                        <td className="td">
                          <Link to={`/sales/${o.id}`} className="font-mono text-xs font-medium text-brand-600 hover:underline">
                            {o.order_number}
                          </Link>
                        </td>
                        <td className="td">{o.customer_name || `Customer #${o.customer_id}`}</td>
                        <td className="td"><Badge tone={statusTone(o.status)}>{o.status}</Badge></td>
                        <td className="td text-right font-semibold">{formatCurrency(o.total_amount)}</td>
                        <td className="td text-slate-500">{formatDateTime(o.created_at)}</td>
                      </tr>
                      {expanded === o.id && (
                        <tr key={`${o.id}-items`} className="bg-slate-50/60">
                          <td className="td"></td>
                          <td colSpan={5} className="td">
                            <div className="rounded-lg border border-slate-200 bg-white">
                              <table className="min-w-full">
                                <thead>
                                  <tr>
                                    <th className="th">Item</th>
                                    <th className="th">SKU</th>
                                    <th className="th text-right">Qty</th>
                                    <th className="th text-right">Unit price</th>
                                    <th className="th text-right">Line total</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-100">
                                  {o.items.map((it) => (
                                    <tr key={it.id}>
                                      <td className="td font-medium">{it.product_name || `Product #${it.product_id}`}</td>
                                      <td className="td font-mono text-xs text-slate-500">{it.sku || '—'}</td>
                                      <td className="td text-right">{it.quantity}</td>
                                      <td className="td text-right">{formatCurrency(it.unit_price)}</td>
                                      <td className="td text-right font-medium">{formatCurrency(it.line_total)}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={orders} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
