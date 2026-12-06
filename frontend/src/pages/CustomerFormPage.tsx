import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2 } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Customer, CustomerInput } from '../types';
import { ErrorState, Spinner } from '../components/primitives';
import { useToast } from '../components/Toast';
import { FOLLOW_UP_LABELS, FOLLOW_UP_STATUSES } from '../lib/format';

interface FormState {
  name: string;
  phone: string;
  email: string;
  company: string;
  city: string;
  state: string;
  address: string;
  follow_up_status: string;
  notes: string;
}

const emptyForm: FormState = {
  name: '',
  phone: '',
  email: '',
  company: '',
  city: '',
  state: '',
  address: '',
  follow_up_status: 'new',
  notes: '',
};

export default function CustomerFormPage() {
  const { id } = useParams<{ id: string }>();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const toast = useToast();
  const [form, setForm] = useState<FormState>(emptyForm);
  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!isEdit) return;
    let cancelled = false;
    (async () => {
      try {
        const { data } = await api.get<Customer>(`/customers/${id}`);
        if (!cancelled) {
          setForm({
            name: data.name,
            phone: data.phone ?? '',
            email: data.email ?? '',
            company: data.company ?? '',
            city: data.city ?? '',
            state: data.state ?? '',
            address: data.address ?? '',
            follow_up_status: data.follow_up_status,
            notes: data.notes ?? '',
          });
        }
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id, isEdit]);

  const set = (key: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm((prev) => ({ ...prev, [key]: e.target.value }));

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (form.name.trim().length < 2) {
      setFormError('Customer name must be at least 2 characters.');
      return;
    }
    if (form.email.trim() && !form.email.includes('@')) {
      setFormError('Please enter a valid email address.');
      return;
    }
    setSaving(true);
    try {
      const payload: CustomerInput = {
        name: form.name.trim(),
        phone: form.phone.trim() || null,
        email: form.email.trim() || null,
        company: form.company.trim() || null,
        city: form.city.trim() || null,
        state: form.state.trim() || null,
        address: form.address.trim() || null,
        follow_up_status: form.follow_up_status,
        notes: form.notes.trim() || null,
      };
      if (isEdit) {
        await api.put(`/customers/${id}`, payload);
        toast.success('Customer updated');
      } else {
        const { data } = await api.post<Customer>('/customers', payload);
        toast.success('Customer created');
        navigate(`/customers/${data.id}`);
        return;
      }
      navigate(`/customers/${id}`);
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading customer…" />;
  if (error) return <ErrorState message={error} onRetry={() => setError(null)} />;

  return (
    <div>
      <div className="mb-6 flex items-center gap-3">
        <Link to={isEdit ? `/customers/${id}` : '/customers'} className="btn-ghost !px-2.5 !py-2" aria-label="Back">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <h1 className="text-2xl font-bold text-slate-800">
          {isEdit ? 'Edit customer' : 'Add customer'}
        </h1>
      </div>

      <div className="card max-w-2xl p-6">
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          <div>
            <label htmlFor="name" className="label">Full name *</label>
            <input id="name" className="input" value={form.name} onChange={set('name')} required />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="phone" className="label">Phone</label>
              <input id="phone" className="input" value={form.phone} onChange={set('phone')} />
            </div>
            <div>
              <label htmlFor="email" className="label">Email</label>
              <input id="email" type="email" className="input" value={form.email} onChange={set('email')} />
            </div>
            <div>
              <label htmlFor="company" className="label">Company</label>
              <input id="company" className="input" value={form.company} onChange={set('company')} />
            </div>
            <div>
              <label htmlFor="status" className="label">Follow-up status</label>
              <select id="status" className="input" value={form.follow_up_status} onChange={set('follow_up_status')}>
                {FOLLOW_UP_STATUSES.map((s) => (
                  <option key={s} value={s}>{FOLLOW_UP_LABELS[s]}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="city" className="label">City</label>
              <input id="city" className="input" value={form.city} onChange={set('city')} />
            </div>
            <div>
              <label htmlFor="state" className="label">State</label>
              <input id="state" className="input" value={form.state} onChange={set('state')} />
            </div>
          </div>

          <div>
            <label htmlFor="address" className="label">Address</label>
            <textarea id="address" className="input" rows={2} value={form.address} onChange={set('address')} />
          </div>

          <div>
            <label htmlFor="notes" className="label">Notes</label>
            <textarea id="notes" className="input" rows={3} value={form.notes} onChange={set('notes')} />
          </div>

          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-5">
            <Link to={isEdit ? `/customers/${id}` : '/customers'} className="btn-secondary">
              Cancel
            </Link>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Saving…</>
              ) : isEdit ? (
                'Save changes'
              ) : (
                'Create customer'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
