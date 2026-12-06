import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Boxes, Filter, Pencil, Plus, Search } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Page, Product } from '../types';
import { EmptyState, ErrorState, Spinner, StockBadge } from '../components/primitives';
import { Pagination } from '../components/Pagination';
import { formatCurrency } from '../lib/format';

export default function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [products, setProducts] = useState<Page<Product> | null>(null);
  const [categories, setCategories] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const search = searchParams.get('search') ?? '';
  const category = searchParams.get('category') ?? '';
  const lowStock = searchParams.get('low_stock') ?? '';
  const page = Number(searchParams.get('page') ?? '1');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { page };
      if (search) params.search = search;
      if (category) params.category = category;
      if (lowStock) params.low_stock = lowStock === '1' ? 'true' : 'false';
      const [listRes, catRes] = await Promise.all([
        api.get<Page<Product>>('/products', { params }),
        api.get<string[]>('/products/categories'),
      ]);
      setProducts(listRes.data);
      setCategories(catRes.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, search, category, lowStock]);

  useEffect(() => {
    load();
  }, [load]);

  const updateParams = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(changes).forEach(([key, value]) => {
      if (value) next.set(key, value);
      else next.delete(key);
    });
    if (changes.page === null || changes.page === undefined) next.delete('page');
    setSearchParams(next);
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Inventory</h1>
          <p className="mt-1 text-sm text-slate-500">Products, stock levels and reorder thresholds.</p>
        </div>
        <Link to="/products/new" className="btn-primary">
          <Plus className="h-4 w-4" /> Add product
        </Link>
      </div>

      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search by name, SKU, category…"
            value={search}
            onChange={(e) => updateParams({ search: e.target.value || null, page: null })}
          />
        </div>
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-slate-400" />
          <select
            className="input w-auto"
            value={category}
            onChange={(e) => updateParams({ category: e.target.value || null, page: null })}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <select
            className="input w-auto"
            value={lowStock}
            onChange={(e) => updateParams({ low_stock: e.target.value || null, page: null })}
          >
            <option value="">All stock levels</option>
            <option value="1">Low stock only</option>
            <option value="0">In stock</option>
          </select>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading inventory…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !products || products.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Boxes className="h-7 w-7" />}
            title={search || category || lowStock ? 'No products match your filters' : 'No products yet'}
            description={
              search || category || lowStock
                ? 'Try adjusting the search or filters.'
                : 'Add your first product to build the inventory.'
            }
            action={
              !search && !category && !lowStock ? (
                <Link to="/products/new" className="btn-primary">
                  <Plus className="h-4 w-4" /> Add product
                </Link>
              ) : undefined
            }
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
                    <th className="th">SKU</th>
                    <th className="th">Category</th>
                    <th className="th">Vehicle</th>
                    <th className="th text-right">Unit price</th>
                    <th className="th text-right">Qty</th>
                    <th className="th text-right">Threshold</th>
                    <th className="th">Stock</th>
                    <th className="th text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {products.items.map((p) => (
                    <tr key={p.id} className="hover:bg-slate-50">
                      <td className="td font-medium text-slate-800">{p.name}</td>
                      <td className="td font-mono text-xs text-slate-500">{p.sku}</td>
                      <td className="td">{p.category}</td>
                      <td className="td">{p.vehicle_type || '—'}</td>
                      <td className="td text-right">{formatCurrency(p.unit_price)}</td>
                      <td className="td text-right font-medium">{p.quantity}</td>
                      <td className="td text-right text-slate-500">{p.reorder_threshold}</td>
                      <td className="td"><StockBadge low={p.is_low_stock} /></td>
                      <td className="td text-right">
                        <Link
                          to={`/products/${p.id}/edit`}
                          className="btn-ghost !px-2.5 !py-1.5"
                          aria-label={`Edit ${p.name}`}
                        >
                          <Pencil className="h-4 w-4" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={products} onPageChange={(p) => updateParams({ page: String(p) })} />
        </>
      )}
    </div>
  );
}
