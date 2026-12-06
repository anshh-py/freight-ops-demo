import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Pencil, Plus, Search, UserPlus, Users } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Customer, Page } from '../types';
import { EmptyState, ErrorState, Spinner, Badge } from '../components/primitives';
import { Pagination } from '../components/Pagination';
import { FOLLOW_UP_LABELS, FOLLOW_UP_STATUSES, formatDate } from '../lib/format';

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

export default function CustomersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [customers, setCustomers] = useState<Page<Customer> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const search = searchParams.get('search') ?? '';
  const status = searchParams.get('follow_up_status') ?? '';
  const page = Number(searchParams.get('page') ?? '1');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { page };
      if (search) params.search = search;
      if (status) params.follow_up_status = status;
      const { data } = await api.get<Page<Customer>>('/customers', { params });
      setCustomers(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, search, status]);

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
          <h1 className="text-2xl font-bold text-slate-800">Customers</h1>
          <p className="mt-1 text-sm text-slate-500">Manage customer records and follow-ups.</p>
        </div>
        <Link to="/customers/new" className="btn-primary">
          <UserPlus className="h-4 w-4" /> Add customer
        </Link>
      </div>

      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search by name, company, city…"
            value={search}
            onChange={(e) => updateParams({ search: e.target.value || null, page: null })}
          />
        </div>
        <select
          className="input w-auto"
          value={status}
          onChange={(e) => updateParams({ follow_up_status: e.target.value || null, page: null })}
        >
          <option value="">All statuses</option>
          {FOLLOW_UP_STATUSES.map((s) => (
            <option key={s} value={s}>{FOLLOW_UP_LABELS[s]}</option>
          ))}
        </select>
      </div>

      {loading ? (
        <Spinner label="Loading customers…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !customers || customers.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Users className="h-7 w-7" />}
            title={search || status ? 'No customers match your filters' : 'No customers yet'}
            description={search || status ? 'Try adjusting the search or filter.' : 'Add your first customer to get started.'}
            action={
              !search && !status ? (
                <Link to="/customers/new" className="btn-primary">
                  <Plus className="h-4 w-4" /> Add customer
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
                    <th className="th">Name</th>
                    <th className="th">Company</th>
                    <th className="th">Phone</th>
                    <th className="th">City</th>
                    <th className="th">Status</th>
                    <th className="th">Created</th>
                    <th className="th text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {customers.items.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50">
                      <td className="td">
                        <Link to={`/customers/${c.id}`} className="font-medium text-brand-700 hover:underline">
                          {c.name}
                        </Link>
                      </td>
                      <td className="td">{c.company || '—'}</td>
                      <td className="td">{c.phone || '—'}</td>
                      <td className="td">{c.city || '—'}</td>
                      <td className="td">
                        <Badge tone={statusTone(c.follow_up_status)}>
                          {FOLLOW_UP_LABELS[c.follow_up_status] ?? c.follow_up_status}
                        </Badge>
                      </td>
                      <td className="td">{formatDate(c.created_at)}</td>
                      <td className="td text-right">
                        <Link
                          to={`/customers/${c.id}/edit`}
                          className="btn-ghost !px-2.5 !py-1.5"
                          aria-label={`Edit ${c.name}`}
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
          <Pagination page={customers} onPageChange={(p) => updateParams({ page: String(p) })} />
        </>
      )}
    </div>
  );
}
