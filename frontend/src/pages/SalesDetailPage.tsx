import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Ban, CheckCircle2, Loader2, PackageCheck } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { SalesOrder } from '../types';
import { Badge, ErrorState, Spinner, statusTone } from '../components/primitives';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';
import { formatCurrency, formatDateTime, SALES_STATUS_LABELS } from '../lib/format';

function Field({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-1 text-sm text-slate-700">{value ?? '—'}</dd>
    </div>
  );
}

export default function SalesDetailPage() {
  const { id } = useParams<{ id: string }>();
  const toast = useToast();
  const [order, setOrder] = useState<SalesOrder | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [cancelOpen, setCancelOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<SalesOrder>(`/sales/${id}`);
      setOrder(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const transition = async (status: string) => {
    if (!order) return;
    setBusy(status);
    try {
      await api.patch(`/sales/${order.id}/status`, { status });
      toast.success(`Order marked ${SALES_STATUS_LABELS[status]}`);
      setCancelOpen(false);
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
      setCancelOpen(false);
    } finally {
      setBusy(null);
    }
  };

  if (loading) return <Spinner label="Loading sales order…" />;
  if (error || !order) return <ErrorState message={error ?? 'Not found'} onRetry={load} />;

  const canConfirm = order.status === 'pending';
  const canFulfil = order.status === 'confirmed';
  const canCancel = order.status === 'pending' || order.status === 'confirmed';

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to="/sales" className="btn-ghost !px-2.5 !py-2" aria-label="Back">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">{order.order_number}</h1>
            <div className="mt-1">
              <Badge tone={statusTone(order.status)}>
                {SALES_STATUS_LABELS[order.status] ?? order.status}
              </Badge>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {canConfirm && (
            <button type="button" className="btn-primary" onClick={() => transition('confirmed')} disabled={busy !== null}>
              {busy === 'confirmed' ? <><Loader2 className="h-4 w-4 animate-spin" /> Confirming…</> : <><CheckCircle2 className="h-4 w-4" /> Confirm order</>}
            </button>
          )}
          {canFulfil && (
            <button type="button" className="btn-primary" onClick={() => transition('fulfilled')} disabled={busy !== null}>
              {busy === 'fulfilled' ? <><Loader2 className="h-4 w-4 animate-spin" /> Fulfilling…</> : <><PackageCheck className="h-4 w-4" /> Mark fulfilled</>}
            </button>
          )}
          {canCancel && (
            <button type="button" className="btn-danger" onClick={() => setCancelOpen(true)} disabled={busy !== null}>
              <Ban className="h-4 w-4" /> Cancel order
            </button>
          )}
        </div>
      </div>

      <div className="card p-6">
        <dl className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          <Field label="Customer" value={
            <Link to={`/customers/${order.customer_id}`} className="text-brand-600 hover:underline">
              {order.customer_name || `Customer #${order.customer_id}`}
            </Link>
          } />
          <Field label="Created" value={formatDateTime(order.created_at)} />
          <Field label="Total" value={<span className="text-lg font-bold text-slate-800">{formatCurrency(order.total_amount)}</span>} />
        </dl>
      </div>

      <div className="card mt-6 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200">
            <thead className="bg-slate-50">
              <tr>
                <th className="th">Item</th>
                <th className="th">SKU</th>
                <th className="th text-right">Qty</th>
                <th className="th text-right">Unit price</th>
                <th className="th text-right">Line total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {order.items.map((it) => (
                <tr key={it.id}>
                  <td className="td font-medium">{it.product_name || `Product #${it.product_id}`}</td>
                  <td className="td font-mono text-xs text-slate-500">{it.sku || '—'}</td>
                  <td className="td text-right">{it.quantity}</td>
                  <td className="td text-right">{formatCurrency(it.unit_price)}</td>
                  <td className="td text-right font-medium">{formatCurrency(it.line_total)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="bg-slate-50">
              <tr>
                <td colSpan={4} className="td text-right font-semibold text-slate-700">Total</td>
                <td className="td text-right text-base font-bold text-slate-800">{formatCurrency(order.total_amount)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      <ConfirmDialog
        open={cancelOpen}
        title="Cancel sales order"
        message={`Are you sure you want to cancel ${order.order_number}?`}
        confirmLabel="Cancel order"
        busy={busy === 'cancelled'}
        onConfirm={() => transition('cancelled')}
        onCancel={() => setCancelOpen(false)}
      />
    </div>
  );
}
