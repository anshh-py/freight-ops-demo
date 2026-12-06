import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, Trash2, User } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Customer } from '../types';
import { Badge, ErrorState, Spinner } from '../components/primitives';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';
import { FOLLOW_UP_LABELS, formatDate } from '../lib/format';

function statusTone(status: string): 'slate' | 'green' | 'amber' | 'red' | 'blue' {
  switch (status) {
    case 'contacted':
      return 'blue';
    case 'follow_up':
      return 'amber';
    case 'closed':
      return 'green';
    default:
      return 'slate';
  }
}

function Field({ label, value }: { label: string; value?: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-1 text-sm text-slate-700">{value ?? '—'}</dd>
    </div>
  );
}

export default function CustomerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const toast = useToast();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<Customer>(`/customers/${id}`);
      setCustomer(data);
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
      await api.delete(`/customers/${id}`);
      toast.success('Customer deleted');
      navigate('/customers');
    } catch (err) {
      toast.error(getErrorMessage(err));
      setConfirmOpen(false);
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <Spinner label="Loading customer…" />;
  if (error || !customer) return <ErrorState message={error ?? 'Not found'} onRetry={load} />;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to="/customers" className="btn-ghost !px-2.5 !py-2" aria-label="Back to customers">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">{customer.name}</h1>
            <div className="mt-1">
              <Badge tone={statusTone(customer.follow_up_status)}>
                {FOLLOW_UP_LABELS[customer.follow_up_status] ?? customer.follow_up_status}
              </Badge>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Link to={`/customers/${customer.id}/edit`} className="btn-secondary">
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
            <User className="h-6 w-6" />
          </div>
          <div>
            <p className="font-semibold text-slate-800">{customer.company || customer.name}</p>
            <p className="text-sm text-slate-500">Customer #{customer.id}</p>
          </div>
        </div>

        <dl className="mt-6 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Phone" value={customer.phone} />
          <Field label="Email" value={customer.email} />
          <Field label="City" value={customer.city ? `${customer.city}${customer.state ? `, ${customer.state}` : ''}` : customer.state} />
          <Field label="Address" value={customer.address} />
          <Field label="Created" value={formatDate(customer.created_at)} />
          <Field label="Last updated" value={formatDate(customer.updated_at)} />
        </dl>

        <div className="mt-6 border-t border-slate-100 pt-5">
          <h3 className="text-sm font-semibold text-slate-700">Notes</h3>
          <p className="mt-2 text-sm text-slate-600">{customer.notes || 'No notes recorded.'}</p>
        </div>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Delete customer"
        message={`Are you sure you want to delete "${customer.name}"? This cannot be undone.`}
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
