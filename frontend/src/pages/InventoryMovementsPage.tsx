import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowDownLeft, ArrowUpRight, History, Filter } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { InventoryMovement, Page, Product } from '../types';
import { Badge, EmptyState, ErrorState, Spinner } from '../components/primitives';
import { Pagination } from '../components/Pagination';
import { formatDateTime, INVENTORY_MOVEMENT_LABELS } from '../lib/format';

const MOVEMENT_TYPES = ['purchase_received', 'sale_confirmed', 'sale_cancelled', 'manual_adjustment'];

function movementTone(type: string): 'slate' | 'green' | 'red' | 'blue' | 'amber' {
  switch (type) {
    case 'purchase_received':
      return 'green';
    case 'sale_confirmed':
      return 'blue';
    case 'sale_cancelled':
      return 'amber';
    case 'manual_adjustment':
      return 'slate';
    default:
      return 'slate';
  }
}

export default function InventoryMovementsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [movements, setMovements] = useState<Page<InventoryMovement> | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const movementType = searchParams.get('movement_type') ?? '';
  const productId = searchParams.get('product_id') ?? '';
  const page = Number(searchParams.get('page') ?? '1');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { page };
      if (movementType) params.movement_type = movementType;
      if (productId) params.product_id = productId;
      const [movRes, prodRes] = await Promise.all([
        api.get<Page<InventoryMovement>>('/inventory/movements', { params }),
        api.get<{ items: Product[] }>('/products', { params: { page_size: 200 } }),
      ]);
      setMovements(movRes.data);
      setProducts(prodRes.data.items);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, movementType, productId]);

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

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Inventory Movements</h1>
          <p className="mt-1 text-sm text-slate-500">Ledger of every stock change, with the source order.</p>
        </div>
      </div>

      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-slate-400" />
          <select
            className="input w-auto"
            value={movementType}
            onChange={(e) => updateParams({ movement_type: e.target.value || null, page: null })}
          >
            <option value="">All movement types</option>
            {MOVEMENT_TYPES.map((t) => (
              <option key={t} value={t}>{INVENTORY_MOVEMENT_LABELS[t]}</option>
            ))}
          </select>
          <select
            className="input w-auto"
            value={productId}
            onChange={(e) => updateParams({ product_id: e.target.value || null, page: null })}
          >
            <option value="">All products</option>
            {products.map((p) => (
              <option key={p.id} value={String(p.id)}>{p.name}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading movements…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !movements || movements.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<History className="h-7 w-7" />}
            title="No movements found"
            description="Stock changes from purchases and sales will appear here."
          />
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Product</th>
                    <th className="th">Type</th>
                    <th className="th text-right">Change</th>
                    <th className="th text-right">Previous → New</th>
                    <th className="th">Reference</th>
                    <th className="th">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {movements.items.map((m) => {
                    const positive = m.quantity_change > 0;
                    return (
                      <tr key={m.id} className="hover:bg-slate-50">
                        <td className="td">
                          <Link to={`/products?search=${encodeURIComponent(m.sku || '')}`} className="font-medium text-slate-800 hover:underline">
                            {m.product_name || `Product #${m.product_id}`}
                          </Link>
                          <p className="font-mono text-[11px] text-slate-400">{m.sku}</p>
                        </td>
                        <td className="td">
                          <Badge tone={movementTone(m.movement_type)}>
                            {INVENTORY_MOVEMENT_LABELS[m.movement_type] ?? m.movement_type}
                          </Badge>
                        </td>
                        <td className="td text-right">
                          <span className={`inline-flex items-center gap-1 font-semibold ${positive ? 'text-emerald-600' : 'text-red-600'}`}>
                            {positive ? <ArrowUpRight className="h-4 w-4" /> : <ArrowDownLeft className="h-4 w-4" />}
                            {positive ? '+' : ''}{m.quantity_change}
                          </span>
                        </td>
                        <td className="td text-right text-slate-600">
                          {m.previous_quantity} → {m.new_quantity}
                        </td>
                        <td className="td text-slate-500">
                          {m.ref_type && m.ref_id ? (
                            <Link
                              to={m.ref_type === 'purchase_order' ? `/purchase-orders/${m.ref_id}` : `/sales/${m.ref_id}`}
                              className="text-brand-600 hover:underline"
                            >
                              {m.ref_type.replace('_', ' ')} #{m.ref_id}
                            </Link>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td className="td text-slate-500">{formatDateTime(m.created_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={movements} onPageChange={(p) => updateParams({ page: String(p) })} />
        </>
      )}
    </div>
  );
}
