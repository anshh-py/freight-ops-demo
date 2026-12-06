import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Loader2, Plus, Trash2 } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Customer, Product } from '../types';
import { ErrorState, Spinner } from '../components/primitives';
import { useToast } from '../components/Toast';
import { formatCurrency } from '../lib/format';

interface LineState {
  key: number;
  product_id: string;
  quantity: string;
}

let lineKey = 1;

export default function SalesCreatePage() {
  const navigate = useNavigate();
  const toast = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [customerId, setCustomerId] = useState('');
  const [lines, setLines] = useState<LineState[]>([{ key: lineKey++, product_id: '', quantity: '1' }]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [custRes, prodRes] = await Promise.all([
        api.get<{ items: Customer[] }>('/customers', { params: { page_size: 100 } }),
        api.get<{ items: Product[] }>('/products', { params: { page_size: 100 } }),
      ]);
      setCustomers(custRes.data.items);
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
    setLines((prev) => [...prev, { key: lineKey++, product_id: '', quantity: '1' }]);
  };

  const removeLine = (key: number) => {
    setLines((prev) => (prev.length <= 1 ? prev : prev.filter((l) => l.key !== key)));
  };

  const productById = (id: string) => products.find((p) => String(p.id) === id);

  const subtotal = lines.reduce((sum, l) => {
    const p = productById(l.product_id);
    const qty = parseInt(l.quantity, 10);
    if (!p || Number.isNaN(qty) || qty <= 0) return sum;
    return sum + qty * p.unit_price;
  }, 0);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!customerId) {
      setFormError('Select a customer.');
      return;
    }
    const items: { product_id: number; quantity: number }[] = [];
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
      if (qty > p.quantity) {
        setFormError(`Insufficient stock for ${p.name}: only ${p.quantity} available.`);
        return;
      }
      items.push({ product_id: p.id, quantity: qty });
    }

    setSaving(true);
    try {
      const { data } = await api.post<{ id: number }>('/sales', { customer_id: Number(customerId), items });
      toast.success('Sales order created');
      navigate(`/sales/${data.id}`);
    } catch (err) {
      setFormError(getErrorMessage(err));
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading customers & products…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div>
      <div className="mb-6 flex items-center gap-3">
        <Link to="/sales" className="btn-ghost !px-2.5 !py-2" aria-label="Back">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <h1 className="text-2xl font-bold text-slate-800">New sales order</h1>
      </div>

      <div className="card max-w-4xl p-6">
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="customer" className="label">Customer *</label>
              <select id="customer" className="input" value={customerId} onChange={(e) => setCustomerId(e.target.value)} required>
                <option value="">Select a customer…</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.name} ({c.company || 'no company'})</option>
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
                const qty = parseInt(l.quantity, 10);
                const overStock = p ? qty > p.quantity : false;
                return (
                  <div key={l.key} className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-12 sm:items-center">
                    <div className="sm:col-span-6">
                      <select
                        className="input"
                        value={l.product_id}
                        onChange={(e) => setLine(l.key, 'product_id', e.target.value)}
                      >
                        <option value="">Select product…</option>
                        {products.map((pr) => (
                          <option key={pr.id} value={pr.id}>
                            {pr.name} ({pr.sku}) — {pr.quantity} in stock
                          </option>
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
                      <p className="text-sm text-slate-500">
                        {p ? `${formatCurrency(p.unit_price)} each` : '—'}
                      </p>
                      {p && overStock && (
                        <p className="text-xs text-red-600">Exceeds stock ({p.quantity}).</p>
                      )}
                    </div>
                    <div className="sm:col-span-1 flex justify-end">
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
                <p className="text-xs text-slate-400">Prices are taken from the current catalog.</p>
              </div>
            </div>
          </div>

          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-5">
            <Link to="/sales" className="btn-secondary">Cancel</Link>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Creating…</>
              ) : (
                'Create sales order'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
