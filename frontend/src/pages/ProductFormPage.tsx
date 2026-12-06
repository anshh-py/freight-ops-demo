import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2 } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Product, ProductInput } from '../types';
import { ErrorState, Spinner } from '../components/primitives';
import { useToast } from '../components/Toast';

interface FormState {
  sku: string;
  name: string;
  category: string;
  vehicle_type: string;
  unit_price: string;
  quantity: string;
  reorder_threshold: string;
}

const emptyForm: FormState = {
  sku: '',
  name: '',
  category: '',
  vehicle_type: '',
  unit_price: '',
  quantity: '0',
  reorder_threshold: '5',
};

export default function ProductFormPage() {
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
        const { data } = await api.get<Product>(`/products/${id}`);
        if (!cancelled) {
          setForm({
            sku: data.sku,
            name: data.name,
            category: data.category,
            vehicle_type: data.vehicle_type ?? '',
            unit_price: String(data.unit_price),
            quantity: String(data.quantity),
            reorder_threshold: String(data.reorder_threshold),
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

  const set = (key: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((prev) => ({ ...prev, [key]: e.target.value }));

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const price = Number(form.unit_price);
    const qty = Number(form.quantity);
    const threshold = Number(form.reorder_threshold);

    if (form.name.trim().length < 2) {
      setFormError('Product name must be at least 2 characters.');
      return;
    }
    if (form.sku.trim().length < 2) {
      setFormError('SKU must be at least 2 characters.');
      return;
    }
    if (form.category.trim().length < 2) {
      setFormError('Category must be at least 2 characters.');
      return;
    }
    if (form.unit_price === '' || Number.isNaN(price) || price < 0) {
      setFormError('Unit price must be a non-negative number.');
      return;
    }
    if (Number.isNaN(qty) || qty < 0) {
      setFormError('Quantity must be a non-negative integer.');
      return;
    }
    if (Number.isNaN(threshold) || threshold < 0) {
      setFormError('Reorder threshold must be a non-negative integer.');
      return;
    }

    setSaving(true);
    try {
      const payload: ProductInput = {
        sku: form.sku.trim(),
        name: form.name.trim(),
        category: form.category.trim(),
        vehicle_type: form.vehicle_type.trim() || null,
        unit_price: price,
        quantity: qty,
        reorder_threshold: threshold,
      };
      if (isEdit) {
        await api.put(`/products/${id}`, payload);
        toast.success('Product updated');
        navigate('/products');
      } else {
        await api.post('/products', payload);
        toast.success('Product created');
        navigate('/products');
      }
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading product…" />;
  if (error) return <ErrorState message={error} onRetry={() => setError(null)} />;

  return (
    <div>
      <div className="mb-6 flex items-center gap-3">
        <Link to="/products" className="btn-ghost !px-2.5 !py-2" aria-label="Back">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <h1 className="text-2xl font-bold text-slate-800">
          {isEdit ? 'Edit product' : 'Add product'}
        </h1>
      </div>

      <div className="card max-w-2xl p-6">
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="sku" className="label">SKU *</label>
              <input id="sku" className="input font-mono" value={form.sku} onChange={set('sku')} disabled={isEdit} required />
            </div>
            <div>
              <label htmlFor="category" className="label">Category *</label>
              <input id="category" className="input" value={form.category} onChange={set('category')} required />
            </div>
          </div>

          <div>
            <label htmlFor="name" className="label">Product name *</label>
            <input id="name" className="input" value={form.name} onChange={set('name')} required />
          </div>

          <div>
            <label htmlFor="vehicle" className="label">Compatible vehicle category</label>
            <input id="vehicle" className="input" value={form.vehicle_type} onChange={set('vehicle_type')} placeholder="e.g. Truck, Bus, LCV, Trailer" />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="price" className="label">Unit price (₹)</label>
              <input id="price" type="number" min="0" step="0.01" className="input" value={form.unit_price} onChange={set('unit_price')} required />
            </div>
            <div>
              <label htmlFor="qty" className="label">Available quantity</label>
              <input id="qty" type="number" min="0" step="1" className="input" value={form.quantity} onChange={set('quantity')} required />
            </div>
            <div>
              <label htmlFor="threshold" className="label">Reorder threshold</label>
              <input id="threshold" type="number" min="0" step="1" className="input" value={form.reorder_threshold} onChange={set('reorder_threshold')} required />
            </div>
          </div>

          <p className="text-xs text-slate-500">
            A product is flagged as <span className="font-medium text-red-600">low stock</span> when
            its available quantity is at or below the reorder threshold.
          </p>

          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-5">
            <Link to="/products" className="btn-secondary">Cancel</Link>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Saving…</>
              ) : isEdit ? (
                'Save changes'
              ) : (
                'Create product'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
