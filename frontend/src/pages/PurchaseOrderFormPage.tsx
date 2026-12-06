import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Loader2, Plus, Trash2 } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Product, PurchaseOrderInput, Supplier } from '../types';
import { ErrorState, Spinner } from '../components/primitives';
import { useToast } from '../components/Toast';
import { formatCurrency } from '../lib/format';

interface LineState {
  key: number;
  product_id: string;
  quantity: string;
  unit_price: string;
}

let lineKey = 1;

export default function PurchaseOrderFormPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [supplierId, setSupplierId] = useState('');
  const [notes, setNotes] = useState('');
  const [lines, setLines] = useState<LineState[]>([{ key: lineKey++, product_id: '', quantity: '1', unit_price: '' }]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [supRes, prodRes] = await Promise.all([
        api.get<{ items: Supplier[] }>('/suppliers', { params: { page_size: 100 } }),
        api.get<{ items: Product[] }>('/products', { params: { page_size: 100 } }),
      ]);
      setSuppliers(supRes.data.items);
      setProducts(prodRes.data.items);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const setLine = (key: number, field: keyof LineState, value: string) => {
    setLines((prev) => prev.map((l) => (l.key === key ? { ...l, [field]: value } : l)));
  };

  const addLine = () => {
    setLines((prev) => [...prev, { key: lineKey++, product_id: '', quantity: '1', unit_price: '' }]);
  };

  const removeLine = (key: number) => {
    setLines((prev) => (prev.length <= 1 ? prev : prev.filter((l) => l.key !== key)));
  };

  const productById = (id: string) => products.find((p) => String(p.id) === id);

  const subtotal = lines.reduce((sum, l) => {
    const p = productById(l.product_id);
    const qty = parseInt(l.quantity, 10);
    const price = l.unit_price !== '' ? parseFloat(l.unit_price) : p?.unit_price ?? 0;
    if (!p || Number.isNaN(qty) || qty <= 0 || Number.isNaN(price)) return sum;
    return sum + qty * price;
  }, 0);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!supplierId) {
      setFormError('Select a supplier.');
      return;
    }
    const items: { product_id: number; quantity: number; unit_price: number }[] = [];
    for (const l of lines) {
      const p = productById(l.product_id);
      const qty = parseInt(l.quantity, 10);
      if (!p) {
        setFormError('Every line must have a product selected.');
        return;
      }
      if (Number.isNaN(qty) || qty <= 0) {
        setFormError(`Quantity must be a positive number for ${p.name}.`);
        return;
      }
      const price = l.unit_price !== '' ? parseFloat(l.unit_price) : p.unit_price;
      if (Number.isNaN(price) || price < 0) {
        setFormError(`Unit price is invalid for ${p.name}.`);
        return;
      }
      items.push({ product_id: p.id, quantity: qty, unit_price: price });
    }

    const payload: PurchaseOrderInput = {
      supplier_id: Number(supplierId),
      status: 'draft',
      notes: notes.trim() || null,
      items,
    };

    setSaving(true);
    try {
      const { data } = await api.post<{ id: number }>('/purchase-orders', payload);
      toast.success('Purchase order created');
      navigate(`/purchase-orders/${data.id}`);
    } catch (err) {
      setFormError(getErrorMessage(err));
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading suppliers & products…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div>
      <div className="mb-6 flex items-center gap-3">
        <Link to="/purchase-orders" className="btn-ghost !px-2.5 !py-2" aria-label="Back">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <h1 className="text-2xl font-bold text-slate-800">New purchase order</h1>
      </div>

      <div className="card max-w-4xl p-6">
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="supplier" className="label">Supplier *</label>
              <select id="supplier" className="input" value={supplierId} onChange={(e) => setSupplierId(e.target.value)} required>
                <option value="">Select a supplier…</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-700">Line items</h2>
              <button type="button" className="btn-secondary !px-3 !py-1.5" onClick={addLine}>
                <Plus className="h-4 w-4" /> Add line
              </button>
            </div>

            <div className="mt-3 space-y-3">
              {lines.map((l) => {
                const p = productById(l.product_id);
                return (
                  <div key={l.key} className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-12 sm:items-center">
                    <div className="sm:col-span-5">
                      <select
                        className="input"
                        value={l.product_id}
                        onChange={(e) => setLine(l.key, 'product_id', e.target.value)}
                      >
                        <option value="">Select product…</option>
                        {products.map((pr) => (
                          <option key={pr.id} value={pr.id}>{pr.name} ({pr.sku})</option>
                        ))}
                      </select>
                    </div>
                    <div className="sm:col-span-2">
                      <input
                        className="input"
                        type="number"
                        min={1}
                        placeholder="Qty"
                        value={l.quantity}
                        onChange={(e) => setLine(l.key, 'quantity', e.target.value)}
                      />
                    </div>
                    <div className="sm:col-span-3">
                      <div className="relative">
                        <input
                          className="input"
                          type="number"
                          min={0}
                          step="0.01"
                          placeholder={p ? `Price (default ${p.unit_price})` : 'Unit price'}
                          value={l.unit_price}
                          onChange={(e) => setLine(l.key, 'unit_price', e.target.value)}
                        />
                      </div>
                    </div>
                    <div className="sm:col-span-2 flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-slate-700">
                        {p ? formatCurrency((parseInt(l.quantity, 10) || 0) * (l.unit_price !== '' ? parseFloat(l.unit_price) : p.unit_price)) : '—'}
                      </span>
                      <button
                        type="button"
                        className="btn-ghost !px-2 !py-1 text-red-500"
                        onClick={() => removeLine(l.key)}
                        disabled={lines.length <= 1}
                        aria-label="Remove line"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-4 flex justify-end border-t border-slate-100 pt-4">
              <div className="text-right">
                <p className="text-sm text-slate-500">Subtotal</p>
                <p className="text-xl font-bold text-slate-800">{formatCurrency(subtotal)}</p>
              </div>
            </div>
          </div>

          <div>
            <label htmlFor="notes" className="label">Notes</label>
            <textarea id="notes" className="input" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>

          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-5">
            <Link to="/purchase-orders" className="btn-secondary">Cancel</Link>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Creating…</>
              ) : (
                'Create purchase order'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
