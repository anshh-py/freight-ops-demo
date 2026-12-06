import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ClipboardList, Filter, Plus } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Page, PurchaseOrder } from '../types';
import { Badge, EmptyState, ErrorState, Spinner, statusTone } from '../components/primitives';
import { Pagination } from '../components/Pagination';
import { formatCurrency, formatDateTime, PURCHASE_ORDER_STATUSES, PURCHASE_ORDER_STATUS_LABELS } from '../lib/format';

export default function PurchaseOrdersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [orders, setOrders] = useState<Page<PurchaseOrder> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const status = searchParams.get('status') ?? '';
  const page = Number(searchParams.get('page') ?? '1');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { page };
      if (status) params.status = status;
      const { data } = await api.get<Page<PurchaseOrder>>('/purchase-orders', { params });
      setOrders(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, status]);

  useEffect(() => {
    load();
  }, [load]);

  const updateParams = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(changes).forEach(([key, value]) => {
      if (value) next.set(key, value);
      else next.delete(key);
    });
    setSearchParams(next);
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Purchase Orders</h1>
          <p className="mt-1 text-sm text-slate-500">Procurement orders placed with suppliers.</p>
        </div>
        <Link to="/purchase-orders/new" className="btn-primary">
          <Plus className="h-4 w-4" /> New purchase order
        </Link>
      </div>

      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-slate-400" />
          <select
            className="input w-auto"
            value={status}
            onChange={(e) => updateParams({ status: e.target.value || null, page: null })}
          >
            <option value="">All statuses</option>
            {PURCHASE_ORDER_STATUSES.map((s) => (
              <option key={s} value={s}>{PURCHASE_ORDER_STATUS_LABELS[s]}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading purchase orders…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !orders || orders.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<ClipboardList className="h-7 w-7" />}
            title={status ? 'No purchase orders with this status' : 'No purchase orders yet'}
            description={status ? 'Try a different status filter.' : 'Create your first purchase order to start procurement.'}
            action={
              !status ? (
                <Link to="/purchase-orders/new" className="btn-primary">
                  <Plus className="h-4 w-4" /> New purchase order
                </Link>
              ) : undefined
            }
          />
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">PO</th>
                    <th className="th">Supplier</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Total</th>
                    <th className="th">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {orders.items.map((o) => (
                    <tr key={o.id} className="hover:bg-slate-50">
                      <td className="td">
                        <Link to={`/purchase-orders/${o.id}`} className="font-mono text-xs font-medium text-brand-600 hover:underline">
                          {o.po_number}
                        </Link>
                      </td>
                      <td className="td">{o.supplier_name || `Supplier #${o.supplier_id}`}</td>
                      <td className="td">
                        <Badge tone={statusTone(o.status)}>
                          {PURCHASE_ORDER_STATUS_LABELS[o.status] ?? o.status}
                        </Badge>
                      </td>
                      <td className="td text-right font-semibold">{formatCurrency(o.total_amount)}</td>
                      <td className="td text-slate-500">{formatDateTime(o.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={orders} onPageChange={(p) => updateParams({ page: String(p) })} />
        </>
      )}
    </div>
  );
}
