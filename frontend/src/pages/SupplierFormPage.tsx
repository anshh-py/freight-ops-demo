import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2 } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Supplier, SupplierInput } from '../types';
import { ErrorState, Spinner } from '../components/primitives';
import { useToast } from '../components/Toast';

interface FormState {
  name: string;
  contact_person: string;
  phone: string;
  email: string;
  address: string;
  city: string;
  state: string;
  gstin: string;
  notes: string;
}

const emptyForm: FormState = {
  name: '',
  contact_person: '',
  phone: '',
  email: '',
  address: '',
  city: '',
  state: '',
  gstin: '',
  notes: '',
};

export default function SupplierFormPage() {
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
        const { data } = await api.get<Supplier>(`/suppliers/${id}`);
        if (!cancelled) {
          setForm({
            name: data.name,
            contact_person: data.contact_person ?? '',
            phone: data.phone ?? '',
            email: data.email ?? '',
            address: data.address ?? '',
            city: data.city ?? '',
            state: data.state ?? '',
            gstin: data.gstin ?? '',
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

  const set = (key: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm((prev) => ({ ...prev, [key]: e.target.value }));

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (form.name.trim().length < 2) {
      setFormError('Supplier name must be at least 2 characters.');
      return;
    }
    if (form.email.trim() && !form.email.includes('@')) {
      setFormError('Please enter a valid email address.');
      return;
    }
    setSaving(true);
    try {
      const payload: SupplierInput = {
        name: form.name.trim(),
        contact_person: form.contact_person.trim() || null,
        phone: form.phone.trim() || null,
        email: form.email.trim() || null,
        address: form.address.trim() || null,
        city: form.city.trim() || null,
        state: form.state.trim() || null,
        gstin: form.gstin.trim() || null,
        notes: form.notes.trim() || null,
      };
      if (isEdit) {
        await api.put(`/suppliers/${id}`, payload);
        toast.success('Supplier updated');
        navigate(`/suppliers/${id}`);
      } else {
        const { data } = await api.post<Supplier>('/suppliers', payload);
        toast.success('Supplier created');
        navigate(`/suppliers/${data.id}`);
      }
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading supplier…" />;
  if (error) return <ErrorState message={error} onRetry={() => setError(null)} />;

  return (
    <div>
      <div className="mb-6 flex items-center gap-3">
        <Link to={isEdit ? `/suppliers/${id}` : '/suppliers'} className="btn-ghost !px-2.5 !py-2" aria-label="Back">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <h1 className="text-2xl font-bold text-slate-800">
          {isEdit ? 'Edit supplier' : 'Add supplier'}
        </h1>
      </div>

      <div className="card max-w-2xl p-6">
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="name" className="label">Supplier name *</label>
              <input id="name" className="input" value={form.name} onChange={set('name')} required />
            </div>
            <div>
              <label htmlFor="contact" className="label">Contact person</label>
              <input id="contact" className="input" value={form.contact_person} onChange={set('contact_person')} />
            </div>
            <div>
              <label htmlFor="phone" className="label">Phone</label>
              <input id="phone" className="input" value={form.phone} onChange={set('phone')} />
            </div>
            <div>
              <label htmlFor="email" className="label">Email</label>
              <input id="email" type="email" className="input" value={form.email} onChange={set('email')} />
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

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="gstin" className="label">GSTIN</label>
              <input id="gstin" className="input" value={form.gstin} onChange={set('gstin')} />
            </div>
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
            <Link to={isEdit ? `/suppliers/${id}` : '/suppliers'} className="btn-secondary">
              Cancel
            </Link>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Saving…</>
              ) : isEdit ? (
                'Save changes'
              ) : (
                'Create supplier'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
