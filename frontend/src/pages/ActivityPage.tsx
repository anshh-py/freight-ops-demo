import { useCallback, useEffect, useState } from 'react';
import { Activity } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { ActivityItem, Page } from '../types';
import { EmptyState, ErrorState, Spinner } from '../components/primitives';
import { Pagination } from '../components/Pagination';
import { formatDateTime } from '../lib/format';

function entityIcon(entity: string) {
  const tone = (() => {
    switch (entity) {
      case 'customer':
        return 'bg-brand-50 text-brand-600';
      case 'product':
        return 'bg-emerald-50 text-emerald-600';
      case 'sales_order':
        return 'bg-amber-50 text-amber-600';
      default:
        return 'bg-slate-100 text-slate-500';
    }
  })();
  return tone;
}

export default function ActivityPage() {
  const [activity, setActivity] = useState<Page<ActivityItem> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<Page<ActivityItem>>('/activity', { params: { page } });
      setActivity(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-800">Activity Log</h1>
        <p className="mt-1 text-sm text-slate-500">Recent actions across customers, products and sales.</p>
      </div>

      {loading ? (
        <Spinner label="Loading activity…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !activity || activity.items.length === 0 ? (
        <div className="card">
          <EmptyState icon={<Activity className="h-7 w-7" />} title="No activity recorded" />
        </div>
      ) : (
        <>
          <div className="card">
            <ul className="divide-y divide-slate-100">
              {activity.items.map((a) => (
                <li key={a.id} className="flex items-start gap-4 px-5 py-4">
                  <div className={`mt-0.5 flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full ${entityIcon(a.entity_type)}`}>
                    <Activity className="h-5 w-5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm text-slate-700">{a.description}</p>
                    <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-medium text-slate-500">
                        {a.entity_type.replace('_', ' ')}
                      </span>
                      <span>{a.action}</span>
                    </div>
                  </div>
                  <span className="flex-shrink-0 text-xs text-slate-400">{formatDateTime(a.created_at)}</span>
                </li>
              ))}
            </ul>
          </div>
          <Pagination page={activity} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
