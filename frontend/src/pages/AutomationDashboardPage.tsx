import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Play,
  RefreshCw,
  Workflow,
  Zap,
} from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type {
  AutomationEvent,
  AutomationStats,
  AutomationWorkflow,
  Page,
} from '../types';
import { Badge, EmptyState, ErrorState, PageHeader, Spinner } from '../components/primitives';
import { useToast } from '../components/Toast';
import { eventStatusTone } from '../lib/automation';
import { formatDateTime } from '../lib/format';

function StatCard({
  icon,
  label,
  value,
  tone = 'brand',
  to,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  tone?: 'brand' | 'green' | 'amber' | 'red' | 'slate' | 'blue';
  to?: string;
}) {
  const tones: Record<string, string> = {
    brand: 'bg-brand-50 text-brand-600',
    green: 'bg-emerald-50 text-emerald-600',
    amber: 'bg-amber-50 text-amber-600',
    red: 'bg-red-50 text-red-600',
    slate: 'bg-slate-100 text-slate-600',
    blue: 'bg-brand-50 text-brand-600',
  };
  const inner = (
    <div className="card p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
          <p className="mt-2 text-2xl font-bold text-slate-800">{value}</p>
        </div>
        <div className={`flex h-11 w-11 items-center justify-center rounded-lg ${tones[tone]}`}>
          {icon}
        </div>
      </div>
    </div>
  );
  return to ? <Link to={to}>{inner}</Link> : inner;
}

export default function AutomationDashboardPage() {
  const [stats, setStats] = useState<AutomationStats | null>(null);
  const [workflows, setWorkflows] = useState<AutomationWorkflow[]>([]);
  const [recent, setRecent] = useState<AutomationEvent[]>([]);
  const [failed, setFailed] = useState<AutomationEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [processing, setProcessing] = useState(false);
  const [toggling, setToggling] = useState<number | null>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsRes, wfRes, recentRes, failedRes] = await Promise.all([
        api.get<AutomationStats>('/events/stats'),
        api.get<Page<AutomationWorkflow>>('/workflows', { params: { page_size: 100 } }),
        api.get<Page<AutomationEvent>>('/events', { params: { page: 1, page_size: 6 } }),
        api.get<Page<AutomationEvent>>('/events', { params: { status: 'failed', page_size: 4 } }),
      ]);
      setStats(statsRes.data);
      setWorkflows(wfRes.data.items);
      setRecent(recentRes.data.items);
      setFailed(failedRes.data.items);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runBatch = useCallback(async () => {
    setProcessing(true);
    try {
      const { data } = await api.post('/events/process-batch', null, { params: { limit: 50 } });
      toast.success(`Processed batch: ${typeof data === 'object' && data !== null ? JSON.stringify(data) : data}`);
      load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setProcessing(false);
    }
  }, [load, toast]);

  const toggleWorkflow = useCallback(
    async (wf: AutomationWorkflow) => {
      setToggling(wf.id);
      try {
        const { data } = await api.patch<AutomationWorkflow>(`/workflows/${wf.id}`, {
          enabled: !wf.enabled,
        });
        setWorkflows((prev) => prev.map((w) => (w.id === wf.id ? data : w)));
        toast.success(`${data.enabled ? 'Enabled' : 'Disabled'} “${data.name}”`);
      } catch (err) {
        toast.error(getErrorMessage(err));
      } finally {
        setToggling(null);
      }
    },
    [toast]
  );

  if (loading) return <Spinner label="Loading automation…" />;
  if (error || !stats) return <ErrorState message={error ?? 'No data'} onRetry={load} />;

  return (
    <div>
      <PageHeader
        title="Automation Dashboard"
        subtitle="Event-driven processing, workflows and integrations."
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>
              <RefreshCw className="h-4 w-4" /> Refresh
            </button>
            <button type="button" className="btn-primary" onClick={runBatch} disabled={processing}>
              <Play className="h-4 w-4" /> {processing ? 'Processing…' : 'Process batch'}
            </button>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard to="/automation/events" icon={<Zap className="h-5 w-5" />} label="Total events" value={stats.total_events} />
        <StatCard to="/automation/events?status=pending" icon={<Clock className="h-5 w-5" />} label="Pending" value={stats.pending_events} tone="amber" />
        <StatCard to="/automation/events?status=processed" icon={<CheckCircle2 className="h-5 w-5" />} label="Processed" value={stats.processed_events} tone="green" />
        <StatCard to="/automation/events?status=failed" icon={<AlertTriangle className="h-5 w-5" />} label="Failed" value={stats.failed_events} tone="red" />
        <StatCard to="/automation/workflows" icon={<Workflow className="h-5 w-5" />} label="Active workflows" value={stats.active_workflows} tone="blue" />
        <StatCard to="/automation/workflows" icon={<Activity className="h-5 w-5" />} label="Workflow executions" value={stats.total_workflow_executions} />
        <StatCard to="/automation/workflows" icon={<AlertTriangle className="h-5 w-5" />} label="Failed executions" value={stats.failed_workflow_executions} tone="red" />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Workflows */}
        <div className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Workflows</h2>
            <Link to="/automation/workflows" className="text-xs font-medium text-brand-600 hover:underline">
              Manage
            </Link>
          </div>
          {workflows.length === 0 ? (
            <EmptyState title="No workflows" description="Seeded workflows will appear here." />
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {workflows.map((wf) => (
                <li key={wf.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-700">{wf.name}</p>
                    <p className="truncate text-xs text-slate-400">{wf.trigger_event_type}</p>
                  </div>
                  <button
                    type="button"
                    disabled={toggling === wf.id}
                    onClick={() => toggleWorkflow(wf)}
                    className={`relative inline-flex h-6 w-11 flex-shrink-0 items-center rounded-full transition-colors ${
                      wf.enabled ? 'bg-brand-500' : 'bg-slate-300'
                    }`}
                    aria-label={wf.enabled ? 'Disable workflow' : 'Enable workflow'}
                    aria-pressed={wf.enabled}
                  >
                    <span
                      className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
                        wf.enabled ? 'translate-x-6' : 'translate-x-1'
                      }`}
                    />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Recent events */}
        <div className="card p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Recent events</h2>
            <Link to="/automation/events" className="text-xs font-medium text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {recent.length === 0 ? (
            <EmptyState title="No events yet" description="Business actions will publish events here." />
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {recent.map((e) => (
                <li key={e.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-mono text-xs font-medium text-slate-700">{e.type}</p>
                    <p className="text-xs text-slate-400">{formatDateTime(e.created_at)}</p>
                  </div>
                  <Badge tone={eventStatusTone(e.status)}>{e.status}</Badge>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Recent failures */}
      <div className="card mt-6 p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-700">Recent failed events</h2>
          <Link to="/automation/events?status=failed" className="text-xs font-medium text-brand-600 hover:underline">
            View all
          </Link>
        </div>
        {failed.length === 0 ? (
          <EmptyState title="No failures" description="No events are currently in a failed state." />
        ) : (
          <ul className="mt-3 divide-y divide-slate-100">
            {failed.map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-mono text-xs font-medium text-slate-700">{e.type}</p>
                  <p className="truncate text-xs text-red-500">{e.error || 'Processing failed'}</p>
                </div>
                <span className="text-xs text-slate-400">{formatDateTime(e.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
