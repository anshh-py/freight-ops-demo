import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CalendarClock, CheckCircle2, Loader2, Pencil, Plus, XCircle } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Customer, FollowUp, FollowUpInput } from '../types';
import { Badge, EmptyState, ErrorState, Spinner, statusTone } from '../components/primitives';
import { Modal } from '../components/Modal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';
import { formatDate, FOLLOW_UP_STATUS_LABELS } from '../lib/format';

interface FormState {
  customer_id: string;
  title: string;
  description: string;
  scheduled_date: string;
}

const emptyForm: FormState = { customer_id: '', title: '', description: '', scheduled_date: '' };

export default function FollowUpsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const toast = useToast();
  const [rows, setRows] = useState<{ items: FollowUp[]; total: number } | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [cancelTarget, setCancelTarget] = useState<FollowUp | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const status = searchParams.get('status') ?? '';
  const overdue = searchParams.get('overdue') ?? '';

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | boolean> = {};
      if (status) params.status = status;
      if (overdue) params.overdue = true;
      const [fuRes, custRes] = await Promise.all([
        api.get<{ items: FollowUp[]; total: number }>('/follow-ups', { params }),
        api.get<{ items: Customer[] }>('/customers', { params: { page_size: 100 } }),
      ]);
      setRows(fuRes.data);
      setCustomers(custRes.data.items);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [status, overdue]);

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

  const openCreate = () => {
    setEditingId(null);
    const today = new Date().toISOString().slice(0, 10);
    setForm({ ...emptyForm, scheduled_date: today });
    setFormError(null);
    setModalOpen(true);
  };

  const openEdit = (f: FollowUp) => {
    setEditingId(f.id);
    setForm({
      customer_id: String(f.customer_id),
      title: f.title,
      description: f.description ?? '',
      scheduled_date: f.scheduled_date.slice(0, 10),
    });
    setFormError(null);
    setModalOpen(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!form.customer_id) {
      setFormError('Select a customer.');
      return;
    }
    if (form.title.trim().length < 2) {
      setFormError('Title must be at least 2 characters.');
      return;
    }
    if (!form.scheduled_date) {
      setFormError('Scheduled date is required.');
      return;
    }
    const payload: FollowUpInput = {
      customer_id: Number(form.customer_id),
      title: form.title.trim(),
      description: form.description.trim() || null,
      scheduled_date: form.scheduled_date,
    };
    setSaving(true);
    try {
      if (editingId) {
        await api.put(`/follow-ups/${editingId}`, payload);
        toast.success('Follow-up updated');
      } else {
        await api.post('/follow-ups', payload);
        toast.success('Follow-up created');
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleComplete = async (f: FollowUp) => {
    try {
      await api.post(`/follow-ups/${f.id}/complete`);
      toast.success('Follow-up completed');
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleCancel = async () => {
    if (!cancelTarget) return;
    setCancelling(true);
    try {
      await api.post(`/follow-ups/${cancelTarget.id}/cancel`);
      toast.success('Follow-up cancelled');
      setCancelTarget(null);
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
      setCancelTarget(null);
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Customer Follow-ups</h1>
          <p className="mt-1 text-sm text-slate-500">Scheduled actions and reminders for customers.</p>
        </div>
        <button type="button" className="btn-primary" onClick={openCreate}>
          <Plus className="h-4 w-4" /> New follow-up
        </button>
      </div>

      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className={status === '' && overdue === '' ? 'btn-primary !px-3 !py-1.5' : 'btn-secondary !px-3 !py-1.5'}
            onClick={() => { updateParams({ status: null, overdue: null }); }}
          >
            All
          </button>
          <button
            type="button"
            className={status === 'pending' ? 'btn-primary !px-3 !py-1.5' : 'btn-secondary !px-3 !py-1.5'}
            onClick={() => updateParams({ status: status === 'pending' ? null : 'pending', overdue: null })}
          >
            Pending
          </button>
          <button
            type="button"
            className={overdue === '1' ? 'btn-primary !px-3 !py-1.5' : 'btn-secondary !px-3 !py-1.5'}
            onClick={() => updateParams({ overdue: overdue === '1' ? null : '1', status: null })}
          >
            Overdue
          </button>
          <button
            type="button"
            className={status === 'completed' ? 'btn-primary !px-3 !py-1.5' : 'btn-secondary !px-3 !py-1.5'}
            onClick={() => updateParams({ status: status === 'completed' ? null : 'completed', overdue: null })}
          >
            Completed
          </button>
          <button
            type="button"
            className={status === 'cancelled' ? 'btn-primary !px-3 !py-1.5' : 'btn-secondary !px-3 !py-1.5'}
            onClick={() => updateParams({ status: status === 'cancelled' ? null : 'cancelled', overdue: null })}
          >
            Cancelled
          </button>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading follow-ups…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !rows || rows.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<CalendarClock className="h-7 w-7" />}
            title="No follow-ups"
            description="Create a follow-up to track customer outreach."
          />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="th">Title</th>
                  <th className="th">Customer</th>
                  <th className="th">Scheduled</th>
                  <th className="th">Status</th>
                  <th className="th text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.items.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50">
                    <td className="td">
                      <p className="font-medium text-slate-800">{f.title}</p>
                      {f.description && <p className="text-xs text-slate-500">{f.description}</p>}
                    </td>
                    <td className="td">{f.customer_name || `Customer #${f.customer_id}`}</td>
                    <td className="td">
                      <span className={f.is_overdue ? 'font-medium text-red-600' : 'text-slate-600'}>
                        {formatDate(f.scheduled_date)}
                      </span>
                      {f.is_overdue && <span className="ml-2"> <Badge tone="red">Overdue</Badge></span>}
                    </td>
                    <td className="td">
                      <Badge tone={statusTone(f.status)}>
                        {FOLLOW_UP_STATUS_LABELS[f.status] ?? f.status}
                      </Badge>
                    </td>
                    <td className="td text-right">
                      <div className="flex items-center justify-end gap-1">
                        {(f.status === 'pending') && (
                          <>
                            <button type="button" className="btn-ghost !px-2 !py-1 text-emerald-600" onClick={() => handleComplete(f)} aria-label="Complete">
                              <CheckCircle2 className="h-4 w-4" />
                            </button>
                            <button type="button" className="btn-ghost !px-2 !py-1" onClick={() => openEdit(f)} aria-label="Edit">
                              <Pencil className="h-4 w-4" />
                            </button>
                            <button type="button" className="btn-ghost !px-2 !py-1 text-red-500" onClick={() => setCancelTarget(f)} aria-label="Cancel">
                              <XCircle className="h-4 w-4" />
                            </button>
                          </>
                        )}
                        {f.status === 'completed' && (
                          <button type="button" className="btn-ghost !px-2 !py-1" onClick={() => openEdit(f)} aria-label="Edit">
                            <Pencil className="h-4 w-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {modalOpen && (
        <Modal title={editingId ? 'Edit follow-up' : 'New follow-up'} onClose={() => setModalOpen(false)}>
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div>
            <label htmlFor="fu-customer" className="label">Customer *</label>
            <select id="fu-customer" className="input" value={form.customer_id} onChange={(e) => setForm((p) => ({ ...p, customer_id: e.target.value }))} required>
              <option value="">Select customer…</option>
              {customers.map((c) => (
                <option key={c.id} value={String(c.id)}>{c.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="fu-title" className="label">Title *</label>
            <input id="fu-title" className="input" value={form.title} onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))} required />
          </div>
          <div>
            <label htmlFor="fu-desc" className="label">Description</label>
            <textarea id="fu-desc" className="input" rows={3} value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} />
          </div>
          <div>
            <label htmlFor="fu-date" className="label">Scheduled date *</label>
            <input id="fu-date" type="date" className="input" value={form.scheduled_date} onChange={(e) => setForm((p) => ({ ...p, scheduled_date: e.target.value }))} required />
          </div>

          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{formError}</div>
          )}

          <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
            <button type="button" className="btn-secondary" onClick={() => setModalOpen(false)} disabled={saving}>Cancel</button>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? <><Loader2 className="h-4 w-4 animate-spin" /> Saving…</> : editingId ? 'Save changes' : 'Create follow-up'}
            </button>
          </div>
        </form>
        </Modal>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel follow-up"
        message={`Are you sure you want to cancel "${cancelTarget?.title}"?`}
        confirmLabel="Cancel follow-up"
        busy={cancelling}
        onConfirm={handleCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
