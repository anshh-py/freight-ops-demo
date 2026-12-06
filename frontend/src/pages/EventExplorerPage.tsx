import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BookOpen, RefreshCw, RotateCcw } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { AutomationEvent, Page } from '../types';
import { Badge, EmptyState, ErrorState, PageHeader, Spinner } from '../components/primitives';
import { Modal } from '../components/Modal';
import { Pagination } from '../components/Pagination';
import { useToast } from '../components/Toast';
import { EVENT_STATUSES, EVENT_TYPES, eventStatusTone } from '../lib/automation';
import { formatDateTime } from '../lib/format';

export default function EventExplorerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [events, setEvents] = useState<Page<AutomationEvent> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AutomationEvent | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [retrying, setRetrying] = useState<number | null>(null);
  const toast = useToast();

  const type = searchParams.get('type') ?? '';
  const status = searchParams.get('status') ?? '';

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, number | string> = { page };
      if (type) params.type = type;
      if (status) params.status = status;
      const { data } = await api.get<Page<AutomationEvent>>('/events', { params });
      setEvents(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, type, status]);

  useEffect(() => {
    setPage(1);
  }, [type, status]);

  useEffect(() => {
    load();
  }, [load]);

  const updateFilter = (key: 'type' | 'status', value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    setSearchParams(next);
  };

  const openDetail = useCallback(async (id: number) => {
    setDetailLoading(true);
    try {
      const { data } = await api.get<AutomationEvent>(`/events/${id}`);
      setSelected(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDetailLoading(false);
    }
  }, [toast]);

  const retry = useCallback(
    async (id: number) => {
      setRetrying(id);
      try {
        const { data } = await api.post<AutomationEvent>(`/events/${id}/retry`);
        toast.success(`Event returned to ${data.status}.`);
        setSelected(data);
        load();
      } catch (err) {
        toast.error(getErrorMessage(err));
      } finally {
        setRetrying(null);
      }
    },
    [load, toast]
  );

  const isRetryable = selected && (selected.status === 'failed' || selected.status === 'retrying');

  return (
    <div>
      <PageHeader
        title="Event Explorer"
        subtitle="Inspect outbox events, payloads and processing attempts."
        actions={
          <button type="button" className="btn-secondary" onClick={load}>
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
        }
      />

      {/* Filters */}
      <div className="card mb-4 flex flex-wrap items-center gap-3 p-4">
        <label className="flex items-center gap-2 text-sm text-slate-500">
          Type
          <select
            className="input !w-64"
            value={type}
            onChange={(e) => updateFilter('type', e.target.value)}
          >
            <option value="">All types</option>
            {EVENT_TYPES.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-500">
          Status
          <select
            className="input !w-40"
            value={status}
            onChange={(e) => updateFilter('status', e.target.value)}
          >
            <option value="">All statuses</option>
            {EVENT_STATUSES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </label>
      </div>

      {loading ? (
        <Spinner label="Loading events…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !events || events.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<BookOpen className="h-7 w-7" />}
            title="No events match"
            description="No events found for the selected filters. Try clearing a filter."
          />
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Event type</th>
                    <th className="th">Status</th>
                    <th className="th">Retries</th>
                    <th className="th">Created</th>
                    <th className="th text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {events.items.map((e) => (
                    <tr key={e.id} className="hover:bg-slate-50">
                      <td className="td">
                        <button
                          type="button"
                          onClick={() => openDetail(e.id)}
                          className="font-mono text-xs font-medium text-brand-600 hover:underline"
                        >
                          {e.type}
                        </button>
                      </td>
                      <td className="td"><Badge tone={eventStatusTone(e.status)}>{e.status}</Badge></td>
                      <td className="td">{e.retry_count}</td>
                      <td className="td text-slate-500">{formatDateTime(e.created_at)}</td>
                      <td className="td text-right">
                        {(e.status === 'failed' || e.status === 'retrying') && (
                          <button
                            type="button"
                            className="btn-secondary !px-2.5 !py-1 text-xs"
                            onClick={() => retry(e.id)}
                            disabled={retrying === e.id}
                          >
                            <RotateCcw className="h-3.5 w-3.5" /> Retry
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={events} onPageChange={setPage} />
        </>
      )}

      {selected && (
        <Modal title={`Event ${selected.event_id}`} onClose={() => setSelected(null)} wide>
          {detailLoading ? (
            <Spinner label="Loading event…" />
          ) : (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Type</p>
                  <p className="mt-0.5 font-mono text-xs text-slate-700">{selected.type}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Status</p>
                  <Badge tone={eventStatusTone(selected.status)}>{selected.status}</Badge>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Aggregate</p>
                  <p className="mt-0.5 text-xs text-slate-700">
                    {selected.aggregate_type || '—'} / {selected.aggregate_id || '—'}
                  </p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Version</p>
                  <p className="mt-0.5 text-xs text-slate-700">v{selected.version}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Created</p>
                  <p className="mt-0.5 text-xs text-slate-700">{formatDateTime(selected.created_at)}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Retry count</p>
                  <p className="mt-0.5 text-xs text-slate-700">{selected.retry_count}</p>
                </div>
              </div>

              <div>
                <p className="text-xs uppercase tracking-wide text-slate-400">Payload</p>
                <pre className="mt-1 max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 font-mono text-xs text-slate-100">
                  {JSON.stringify(selected.payload, null, 2)}
                </pre>
              </div>

              {selected.error && (
                <div className="rounded-lg border border-red-200 bg-red-50 p-3">
                  <p className="text-xs font-semibold text-red-700">Last error</p>
                  <p className="mt-1 break-words font-mono text-xs text-red-600">{selected.error}</p>
                </div>
              )}

              {isRetryable && (
                <div className="flex justify-end">
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => retry(selected.id)}
                    disabled={retrying === selected.id}
                  >
                    <RotateCcw className="h-4 w-4" />
                    {retrying === selected.id ? 'Retrying…' : 'Retry event'}
                  </button>
                </div>
              )}
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
