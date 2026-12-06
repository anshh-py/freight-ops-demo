import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Building2, Plus, Search } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Page, Supplier } from '../types';
import { EmptyState, ErrorState, Spinner } from '../components/primitives';
import { Pagination } from '../components/Pagination';

export default function SuppliersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [suppliers, setSuppliers] = useState<Page<Supplier> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const search = searchParams.get('search') ?? '';
  const page = Number(searchParams.get('page') ?? '1');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { page };
      if (search) params.search = search;
      const { data } = await api.get<Page<Supplier>>('/suppliers', { params });
      setSuppliers(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, search]);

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
          <h1 className="text-2xl font-bold text-slate-800">Suppliers</h1>
          <p className="mt-1 text-sm text-slate-500">Vendors supplying spare parts in the demo.</p>
        </div>
        <Link to="/suppliers/new" className="btn-primary">
          <Plus className="h-4 w-4" /> Add supplier
        </Link>
      </div>

      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search name, contact, city…"
            value={search}
            onChange={(e) => updateParams({ search: e.target.value || null, page: null })}
          />
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading suppliers…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !suppliers || suppliers.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Building2 className="h-7 w-7" />}
            title={search ? 'No suppliers match your search' : 'No suppliers yet'}
            description={search ? 'Try a different search term.' : 'Add your first supplier to start procurement.'}
            action={
              !search ? (
                <Link to="/suppliers/new" className="btn-primary">
                  <Plus className="h-4 w-4" /> Add supplier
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
                    <th className="th">Supplier</th>
                    <th className="th">Contact</th>
                    <th className="th">Phone</th>
                    <th className="th">City</th>
                    <th className="th">GSTIN</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {suppliers.items.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-50">
                      <td className="td">
                        <Link to={`/suppliers/${s.id}`} className="font-medium text-brand-600 hover:underline">
                          {s.name}
                        </Link>
                      </td>
                      <td className="td">{s.contact_person || '—'}</td>
                      <td className="td">{s.phone || '—'}</td>
                      <td className="td">{s.city || '—'}</td>
                      <td className="td font-mono text-xs text-slate-500">{s.gstin || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={suppliers} onPageChange={(p) => updateParams({ page: String(p) })} />
        </>
      )}
    </div>
  );
}
