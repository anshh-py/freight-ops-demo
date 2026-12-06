import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Building2, Pencil, Trash2 } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Page, PurchaseOrder, Supplier } from '../types';
import { Badge, ErrorState, Spinner, statusTone } from '../components/primitives';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';
import { formatCurrency, formatDate, PURCHASE_ORDER_STATUS_LABELS } from '../lib/format';

function Field({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-1 text-sm text-slate-700">{value ?? '—'}</dd>
    </div>
  );
}

export default function SupplierDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const toast = useToast();
  const [supplier, setSupplier] = useState<Supplier | null>(null);
  const [pos, setPos] = useState<Page<PurchaseOrder> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [supRes, poRes] = await Promise.all([
        api.get<Supplier>(`/suppliers/${id}`),
        api.get<Page<PurchaseOrder>>('/purchase-orders', { params: { supplier_id: id, page_size: 10 } }),
      ]);
      setSupplier(supRes.data);
      setPos(poRes.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await api.delete(`/suppliers/${id}`);
      toast.success('Supplier deleted');
      navigate('/suppliers');
    } catch (err) {
      toast.error(getErrorMessage(err));
      setConfirmOpen(false);
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <Spinner label="Loading supplier…" />;
  if (error || !supplier) return <ErrorState message={error ?? 'Not found'} onRetry={load} />;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to="/suppliers" className="btn-ghost !px-2.5 !py-2" aria-label="Back to suppliers">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">{supplier.name}</h1>
            <p className="mt-1 text-sm text-slate-500">Supplier #{supplier.id}</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Link to={`/suppliers/${supplier.id}/edit`} className="btn-secondary">
            <Pencil className="h-4 w-4" /> Edit
          </Link>
          <button type="button" className="btn-danger" onClick={() => setConfirmOpen(true)}>
            <Trash2 className="h-4 w-4" /> Delete
          </button>
        </div>
      </div>

      <div className="card p-6">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-50 text-brand-600">
            <Building2 className="h-6 w-6" />
          </div>
          <div>
            <p className="font-semibold text-slate-800">{supplier.contact_person || '—'}</p>
            <p className="text-sm text-slate-500">{supplier.email || supplier.phone || 'No contact details'}</p>
          </div>
        </div>

        <dl className="mt-6 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Contact person" value={supplier.contact_person} />
          <Field label="Phone" value={supplier.phone} />
          <Field label="Email" value={supplier.email} />
          <Field label="City" value={supplier.city ? `${supplier.city}${supplier.state ? `, ${supplier.state}` : ''}` : supplier.state} />
          <Field label="Address" value={supplier.address} />
          <Field label="GSTIN" value={supplier.gstin} />
          <Field label="Created" value={formatDate(supplier.created_at)} />
          <Field label="Last updated" value={formatDate(supplier.updated_at)} />
        </dl>

        <div className="mt-6 border-t border-slate-100 pt-5">
          <h3 className="text-sm font-semibold text-slate-700">Notes</h3>
          <p className="mt-2 text-sm text-slate-600">{supplier.notes || 'No notes recorded.'}</p>
        </div>
      </div>

      <div className="card mt-6 p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-700">Purchase orders</h2>
          <Link to={`/purchase-orders?supplier_id=${supplier.id}`} className="text-xs font-medium text-brand-600 hover:underline">
            View all
          </Link>
        </div>
        {!pos || pos.items.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">No purchase orders for this supplier yet.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="th">PO</th>
                  <th className="th">Status</th>
                  <th className="th text-right">Total</th>
                  <th className="th">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pos.items.map((po) => (
                  <tr key={po.id} className="hover:bg-slate-50">
                    <td className="td">
                      <Link to={`/purchase-orders/${po.id}`} className="font-mono text-xs font-medium text-brand-600 hover:underline">
                        {po.po_number}
                      </Link>
                    </td>
                    <td className="td">
                      <Badge tone={statusTone(po.status)}>
                        {PURCHASE_ORDER_STATUS_LABELS[po.status] ?? po.status}
                      </Badge>
                    </td>
                    <td className="td text-right font-medium">{formatCurrency(po.total_amount)}</td>
                    <td className="td text-slate-500">{formatDate(po.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Delete supplier"
        message={`Are you sure you want to delete "${supplier.name}"? This cannot be undone.`}
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
