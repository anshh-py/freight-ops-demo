import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Ban, Loader2, PackageCheck } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { PurchaseOrder } from '../types';
import { Badge, ErrorState, Spinner, statusTone } from '../components/primitives';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { Modal } from '../components/Modal';
import { useToast } from '../components/Toast';
import { formatCurrency, formatDateTime, PURCHASE_ORDER_STATUS_LABELS } from '../lib/format';

function Field({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-1 text-sm text-slate-700">{value ?? '—'}</dd>
    </div>
  );
}

export default function PurchaseOrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const toast = useToast();
  const [order, setOrder] = useState<PurchaseOrder | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [receiveOpen, setReceiveOpen] = useState(false);
  const [receiveQty, setReceiveQty] = useState<Record<number, string>>({});
  const [receiving, setReceiving] = useState(false);

  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<PurchaseOrder>(`/purchase-orders/${id}`);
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

  const canReceive = order && (order.status === 'ordered' || order.status === 'partially_received');
  const canCancel = order && (
    order.status === 'draft' || order.status === 'ordered' || order.status === 'partially_received'
  );

  const openReceive = () => {
    const initial: Record<number, string> = {};
    order?.items.forEach((it) => {
      const outstanding = it.quantity - it.received_quantity;
      initial[it.id] = String(outstanding > 0 ? outstanding : 0);
    });
    setReceiveQty(initial);
    setReceiveOpen(true);
  };

  const handleReceive = async () => {
    if (!order) return;
    const items: { item_id: number; quantity: number }[] = [];
    let invalid = false;
    for (const it of order.items) {
      const outstanding = it.quantity - it.received_quantity;
      if (outstanding <= 0) continue;
      const qty = parseInt(receiveQty[it.id] ?? '', 10);
      if (Number.isNaN(qty) || qty <= 0) {
        toast.error(`Enter a valid quantity for ${it.product_name || 'item'}.`);
        invalid = true;
        break;
      }
      if (qty > outstanding) {
        toast.error(`Cannot receive more than ${outstanding} of ${it.product_name || 'item'}.`);
        invalid = true;
        break;
      }
      items.push({ item_id: it.id, quantity: qty });
    }
    if (invalid) return;
    if (items.length === 0) {
      toast.error('Nothing to receive for this order.');
      return;
    }

    setReceiving(true);
    try {
      await api.post(`/purchase-orders/${order.id}/receive`, { items });
      toast.success('Stock received');
      setReceiveOpen(false);
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setReceiving(false);
    }
  };

  const handleCancel = async () => {
    if (!order) return;
    setCancelling(true);
    try {
      await api.patch(`/purchase-orders/${order.id}/status`, { status: 'cancelled' });
      toast.success('Purchase order cancelled');
      setCancelOpen(false);
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
      setCancelOpen(false);
    } finally {
      setCancelling(false);
    }
  };

  if (loading) return <Spinner label="Loading purchase order…" />;
  if (error || !order) return <ErrorState message={error ?? 'Not found'} onRetry={load} />;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to="/purchase-orders" className="btn-ghost !px-2.5 !py-2" aria-label="Back">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">{order.po_number}</h1>
            <div className="mt-1">
              <Badge tone={statusTone(order.status)}>
                {PURCHASE_ORDER_STATUS_LABELS[order.status] ?? order.status}
              </Badge>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {canReceive && (
            <button type="button" className="btn-primary" onClick={openReceive}>
              <PackageCheck className="h-4 w-4" /> Receive stock
            </button>
          )}
          {canCancel && (
            <button type="button" className="btn-danger" onClick={() => setCancelOpen(true)}>
              <Ban className="h-4 w-4" /> Cancel order
            </button>
          )}
        </div>
      </div>

      <div className="card p-6">
        <dl className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          <Field label="Supplier" value={
            <Link to={`/suppliers/${order.supplier_id}`} className="text-brand-600 hover:underline">
              {order.supplier_name || `Supplier #${order.supplier_id}`}
            </Link>
          } />
          <Field label="Created" value={formatDateTime(order.created_at)} />
          <Field label="Notes" value={order.notes} />
        </dl>
      </div>

      <div className="card mt-6 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200">
            <thead className="bg-slate-50">
              <tr>
                <th className="th">Item</th>
                <th className="th">SKU</th>
                <th className="th text-right">Ordered</th>
                <th className="th text-right">Received</th>
                <th className="th text-right">Outstanding</th>
                <th className="th text-right">Unit price</th>
                <th className="th text-right">Line total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {order.items.map((it) => {
                const outstanding = it.quantity - it.received_quantity;
                return (
                  <tr key={it.id}>
                    <td className="td font-medium">{it.product_name || `Product #${it.product_id}`}</td>
                    <td className="td font-mono text-xs text-slate-500">{it.sku || '—'}</td>
                    <td className="td text-right">{it.quantity}</td>
                    <td className="td text-right text-slate-600">{it.received_quantity}</td>
                    <td className="td text-right font-medium">{outstanding}</td>
                    <td className="td text-right">{formatCurrency(it.unit_price)}</td>
                    <td className="td text-right font-medium">{formatCurrency(it.line_total)}</td>
                  </tr>
                );
              })}
            </tbody>
            <tfoot className="bg-slate-50">
              <tr>
                <td colSpan={6} className="td text-right font-semibold text-slate-700">Total</td>
                <td className="td text-right text-base font-bold text-slate-800">{formatCurrency(order.total_amount)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      {receiveOpen && (
        <Modal title={`Receive stock — ${order.po_number}`} onClose={() => setReceiveOpen(false)} wide>
        <p className="text-sm text-slate-500">
          Enter the quantity received for each line item. Stock is only updated for what you record here.
        </p>
        <div className="mt-4 space-y-3">
          {order.items.map((it) => {
            const outstanding = it.quantity - it.received_quantity;
            if (outstanding <= 0) return null;
            return (
              <div key={it.id} className="flex items-center justify-between gap-4 rounded-lg border border-slate-200 p-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-700">{it.product_name || `Product #${it.product_id}`}</p>
                  <p className="text-xs text-slate-500">Outstanding: {outstanding} units</p>
                </div>
                <input
                  className="input w-24"
                  type="number"
                  min={1}
                  max={outstanding}
                  value={receiveQty[it.id] ?? ''}
                  onChange={(e) => setReceiveQty((prev) => ({ ...prev, [it.id]: e.target.value }))}
                />
              </div>
            );
          })}
        </div>
        <div className="mt-6 flex justify-end gap-3">
          <button type="button" className="btn-secondary" onClick={() => setReceiveOpen(false)} disabled={receiving}>
            Cancel
          </button>
          <button type="button" className="btn-primary" onClick={handleReceive} disabled={receiving}>
            {receiving ? <><Loader2 className="h-4 w-4 animate-spin" /> Receiving…</> : 'Confirm receipt'}
          </button>
        </div>
      </Modal>
      )}

      <ConfirmDialog
        open={cancelOpen}
        title="Cancel purchase order"
        message={`Are you sure you want to cancel ${order.po_number}? This cannot be undone.`}
        confirmLabel="Cancel order"
        busy={cancelling}
        onConfirm={handleCancel}
        onCancel={() => setCancelOpen(false)}
      />
    </div>
  );
}
