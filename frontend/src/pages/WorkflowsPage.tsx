import { useCallback, useEffect, useState } from 'react';
import { ChevronRight, Workflow } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type {
  AutomationWorkflow,
  Page,
  WorkflowExecution,
  WorkflowExecutionDetail,
} from '../types';
import { Badge, EmptyState, ErrorState, PageHeader, Spinner } from '../components/primitives';
import { Modal } from '../components/Modal';
import { Pagination } from '../components/Pagination';
import { useToast } from '../components/Toast';
import { workflowStatusTone } from '../lib/automation';
import { formatDateTime } from '../lib/format';

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<Page<AutomationWorkflow> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [toggling, setToggling] = useState<number | null>(null);
  const [execFlow, setExecFlow] = useState<AutomationWorkflow | null>(null);
  const [executions, setExecutions] = useState<Page<WorkflowExecution> | null>(null);
  const [execPage, setExecPage] = useState(1);
  const [execLoading, setExecLoading] = useState(false);
  const [detail, setDetail] = useState<WorkflowExecutionDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const toast = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<Page<AutomationWorkflow>>('/workflows', { params: { page } });
      setWorkflows(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  const toggle = useCallback(
    async (wf: AutomationWorkflow) => {
      setToggling(wf.id);
      try {
        const { data } = await api.patch<AutomationWorkflow>(`/workflows/${wf.id}`, {
          enabled: !wf.enabled,
        });
        setWorkflows((prev) =>
          prev
            ? { ...prev, items: prev.items.map((w) => (w.id === wf.id ? data : w)) }
            : prev
        );
        toast.success(`${data.enabled ? 'Enabled' : 'Disabled'} “${data.name}”`);
      } catch (err) {
        toast.error(getErrorMessage(err));
      } finally {
        setToggling(null);
      }
    },
    [toast]
  );

  const openExecutions = useCallback(async (wf: AutomationWorkflow) => {
    setExecFlow(wf);
    setExecPage(1);
    setExecLoading(true);
    setExecutions(null);
    try {
      const { data } = await api.get<Page<WorkflowExecution>>(`/workflows/${wf.id}/executions`, {
        params: { page: 1 },
      });
      setExecutions(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExecLoading(false);
    }
  }, [toast]);

  const loadExecutions = useCallback(async () => {
    if (!execFlow) return;
    setExecLoading(true);
    try {
      const { data } = await api.get<Page<WorkflowExecution>>(`/workflows/${execFlow.id}/executions`, {
        params: { page: execPage },
      });
      setExecutions(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExecLoading(false);
    }
  }, [execFlow, execPage, toast]);

  useEffect(() => {
    if (execFlow) loadExecutions();
  }, [execPage, execFlow, loadExecutions]);

  const openDetail = useCallback(async (id: number) => {
    setDetailLoading(true);
    setDetail(null);
    try {
      const { data } = await api.get<WorkflowExecutionDetail>(`/workflows/executions/${id}`);
      setDetail(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDetailLoading(false);
    }
  }, [toast]);

  return (
    <div>
      <PageHeader
        title="Workflow Management"
        subtitle="Predefined automation workflows and their execution history."
      />

      {loading ? (
        <Spinner label="Loading workflows…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !workflows || workflows.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Workflow className="h-7 w-7" />}
            title="No workflows"
            description="Seeded workflows will appear here."
          />
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Workflow</th>
                    <th className="th">Trigger event</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Executions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {workflows.items.map((wf) => (
                    <tr key={wf.id} className="hover:bg-slate-50">
                      <td className="td">
                        <button
                          type="button"
                          className="block text-left"
                          onClick={() => openExecutions(wf)}
                        >
                          <span className="block text-sm font-medium text-brand-600 hover:underline">
                            {wf.name}
                          </span>
                          <span className="mt-0.5 block max-w-md truncate text-xs text-slate-400">
                            {wf.description}
                          </span>
                        </button>
                      </td>
                      <td className="td font-mono text-xs text-slate-500">{wf.trigger_event_type}</td>
                      <td className="td">
                        <button
                          type="button"
                          disabled={toggling === wf.id}
                          onClick={() => toggle(wf)}
                          className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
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
                        <span className="ml-2 text-xs text-slate-500">
                          {wf.enabled ? 'Enabled' : 'Disabled'}
                        </span>
                      </td>
                      <td className="td text-right">
                        <button
                          type="button"
                          className="btn-secondary !px-2.5 !py-1 text-xs"
                          onClick={() => openExecutions(wf)}
                        >
                          History <ChevronRight className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={workflows} onPageChange={setPage} />
        </>
      )}

      {/* Executions modal */}
      {execFlow && (
        <Modal title={`Executions — ${execFlow.name}`} onClose={() => setExecFlow(null)} wide>
          {execLoading && !executions ? (
            <Spinner label="Loading executions…" />
          ) : !executions || executions.items.length === 0 ? (
            <EmptyState
              title="No executions yet"
              description="This workflow runs when its trigger event is processed."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="th">Status</th>
                      <th className="th">Event</th>
                      <th className="th">Started</th>
                      <th className="th text-right">Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {executions.items.map((x) => (
                      <tr key={x.id} className="hover:bg-slate-50">
                        <td className="td">
                          <Badge tone={workflowStatusTone(x.status)}>{x.status}</Badge>
                        </td>
                        <td className="td font-mono text-xs text-slate-500">{x.event_id}</td>
                        <td className="td text-slate-500">{formatDateTime(x.started_at)}</td>
                        <td className="td text-right">
                          <button
                            type="button"
                            className="btn-secondary !px-2.5 !py-1 text-xs"
                            onClick={() => openDetail(x.id)}
                          >
                            Steps
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={executions} onPageChange={setExecPage} />
            </>
          )}
        </Modal>
      )}

      {/* Steps detail modal */}
      {detail && (
        <Modal title={`Execution #${detail.id} steps`} onClose={() => setDetail(null)} wide>
          {detailLoading ? (
            <Spinner label="Loading steps…" />
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Workflow</p>
                  <p className="mt-0.5 text-xs text-slate-700">{detail.workflow_name || '—'}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Status</p>
                  <Badge tone={workflowStatusTone(detail.status)}>{detail.status}</Badge>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Event</p>
                  <p className="mt-0.5 font-mono text-xs text-slate-700">{detail.event_id}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-400">Started</p>
                  <p className="mt-0.5 text-xs text-slate-700">{formatDateTime(detail.started_at)}</p>
                </div>
              </div>
              {detail.error && (
                <div className="rounded-lg border border-red-200 bg-red-50 p-3">
                  <p className="text-xs font-semibold text-red-700">Error</p>
                  <p className="mt-1 break-words font-mono text-xs text-red-600">{detail.error}</p>
                </div>
              )}
              {detail.steps.length === 0 ? (
                <EmptyState title="No steps recorded" />
              ) : (
                <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                  {detail.steps.map((s) => (
                    <li key={s.id} className="p-3">
                      <div className="flex items-center justify-between gap-3">
                        <div>
                          <p className="text-sm font-medium text-slate-700">{s.step_name}</p>
                          <p className="text-xs text-slate-400">{s.step_type}</p>
                        </div>
                        <Badge tone={workflowStatusTone(s.status)}>{s.status}</Badge>
                      </div>
                      {s.output_summary && (
                        <p className="mt-2 break-words text-xs text-slate-600">{s.output_summary}</p>
                      )}
                      {s.error && (
                        <p className="mt-1 break-words font-mono text-xs text-red-500">{s.error}</p>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
