import { useCallback, useEffect, useState } from 'react';
import { Globe, Pencil, Plus, RefreshCw, RotateCcw } from 'lucide-react';
import { api, getErrorMessage } from '../services/api';
import type { Page, WebhookDelivery, WebhookEndpoint } from '../types';
import { Badge, EmptyState, ErrorState, PageHeader, Spinner } from '../components/primitives';
import { Modal } from '../components/Modal';
import { Pagination } from '../components/Pagination';
import { useToast } from '../components/Toast';
import { EVENT_TYPES, deliveryStatusTone } from '../lib/automation';
import { formatDateTime } from '../lib/format';

interface EndpointFormData {
  name: string;
  target_url: string;
  subscribed_event_types: string[];
  enabled: boolean;
}

const EMPTY_FORM: EndpointFormData = {
  name: '',
  target_url: '',
  subscribed_event_types: [],
  enabled: true,
};

export default function WebhooksPage() {
  const [endpoints, setEndpoints] = useState<Page<WebhookEndpoint> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<WebhookEndpoint | null>(null);
  const [form, setForm] = useState<EndpointFormData>(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [toggling, setToggling] = useState<number | null>(null);
  const [deliveriesFor, setDeliveriesFor] = useState<WebhookEndpoint | null>(null);
  const [deliveries, setDeliveries] = useState<Page<WebhookDelivery> | null>(null);
  const [deliveryPage, setDeliveryPage] = useState(1);
  const [deliveryLoading, setDeliveryLoading] = useState(false);
  const [retrying, setRetrying] = useState<number | null>(null);
  const toast = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get<Page<WebhookEndpoint>>('/webhooks', { params: { page } });
      setEndpoints(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  const openCreate = () => {
    setForm(EMPTY_FORM);
    setFormErrors(null);
    setCreating(true);
  };

  const openEdit = (e: WebhookEndpoint) => {
    setForm({
      name: e.name,
      target_url: e.target_url,
      subscribed_event_types: [...e.subscribed_event_types],
      enabled: e.enabled,
    });
    setFormErrors(null);
    setEditing(e);
  };

  const handleSave = useCallback(async () => {
    setFormErrors(null);
    if (!form.name.trim()) {
      setFormErrors('Name is required.');
      return;
    }
    if (!form.target_url.trim()) {
      setFormErrors('Target URL is required.');
      return;
    }
    setSaving(true);
    try {
      const url = editing ? `/webhooks/${editing.id}` : '/webhooks';
      const method = editing ? api.patch : api.post;
      const payload = {
        name: form.name,
        target_url: form.target_url,
        subscribed_event_types: form.subscribed_event_types,
        ...(editing ? { enabled: form.enabled } : {}),
      };
      const { data } = await method<WebhookEndpoint>(url, payload);
      toast.success(editing ? 'Webhook endpoint updated.' : 'Webhook endpoint created.');
      setCreating(false);
      setEditing(null);
      setEndpoints((prev) =>
        prev
          ? {
              ...prev,
              items: editing
                ? prev.items.map((e) => (e.id === editing.id ? data : e))
                : [data, ...prev.items],
            }
          : prev
      );
      load();
    } catch (err) {
      const msg = getErrorMessage(err);
      setFormErrors(msg);
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }, [form, editing, load, toast]);

  const toggleEnable = useCallback(
    async (e: WebhookEndpoint) => {
      setToggling(e.id);
      try {
        const { data } = await api.patch<WebhookEndpoint>(`/webhooks/${e.id}`, {
          enabled: !e.enabled,
        });
        setEndpoints((prev) =>
          prev ? { ...prev, items: prev.items.map((x) => (x.id === e.id ? data : x)) } : prev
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

  const openDeliveries = useCallback(async (e: WebhookEndpoint) => {
    setDeliveriesFor(e);
    setDeliveryPage(1);
    setDeliveryLoading(true);
    setDeliveries(null);
    try {
      const { data } = await api.get<Page<WebhookDelivery>>(`/webhooks/${e.id}/deliveries`, {
        params: { page: 1 },
      });
      setDeliveries(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDeliveryLoading(false);
    }
  }, [toast]);

  const loadDeliveries = useCallback(async () => {
    if (!deliveriesFor) return;
    setDeliveryLoading(true);
    try {
      const { data } = await api.get<Page<WebhookDelivery>>(
        `/webhooks/${deliveriesFor.id}/deliveries`,
        { params: { page: deliveryPage } }
      );
      setDeliveries(data);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setDeliveryLoading(false);
    }
  }, [deliveriesFor, deliveryPage, toast]);

  useEffect(() => {
    if (deliveriesFor) loadDeliveries();
  }, [deliveryPage, deliveriesFor, loadDeliveries]);

  const retryDelivery = useCallback(
    async (id: number) => {
      setRetrying(id);
      try {
        const { data } = await api.post<WebhookDelivery>(`/webhooks/deliveries/${id}/retry`);
        toast.success(`Delivery now: ${data.status}`);
        loadDeliveries();
      } catch (err) {
        toast.error(getErrorMessage(err));
      } finally {
        setRetrying(null);
      }
    },
    [loadDeliveries, toast]
  );

  const toggleEventType = (t: string) => {
    setForm((prev) => ({
      ...prev,
      subscribed_event_types: prev.subscribed_event_types.includes(t)
        ? prev.subscribed_event_types.filter((x) => x !== t)
        : [...prev.subscribed_event_types, t],
    }));
  };

  const formModal = (
    <Modal
      title={editing ? 'Edit webhook endpoint' : 'New webhook endpoint'}
      onClose={() => {
        setCreating(false);
        setEditing(null);
      }}
      wide
    >
      <div className="space-y-4">
        <div>
          <label className="text-xs font-medium text-slate-600">Name</label>
          <input
            className="input mt-1"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="e.g. Inventory sync"
          />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-600">Target URL (public http/https only)</label>
          <input
            className="input mt-1"
            value={form.target_url}
            onChange={(e) => setForm({ ...form, target_url: e.target.value })}
            placeholder="https://example.com/hook"
          />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-600">Subscribed event types</label>
          <div className="mt-2 grid max-h-56 grid-cols-1 gap-1.5 overflow-y-auto rounded-lg border border-slate-200 p-3 sm:grid-cols-2">
            {EVENT_TYPES.map((t) => (
              <label key={t} className="flex items-center gap-2 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={form.subscribed_event_types.includes(t)}
                  onChange={() => toggleEventType(t)}
                  className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                />
                <span className="font-mono">{t}</span>
              </label>
            ))}
          </div>
        </div>
        {editing && (
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input
              type="checkbox"
              checked={form.enabled}
              onChange={(e) => setForm({ ...form, enabled: e.target.checked })}
              className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
            />
            Enable endpoint
          </label>
        )}
        {formErrors && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {formErrors}
          </div>
        )}
        <div className="flex justify-end gap-3">
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setCreating(false);
              setEditing(null);
            }}
            disabled={saving}
          >
            Cancel
          </button>
          <button type="button" className="btn-primary" onClick={handleSave} disabled={saving}>
            {saving ? 'Saving…' : editing ? 'Save changes' : 'Create endpoint'}
          </button>
        </div>
      </div>
    </Modal>
  );

  return (
    <div>
      <PageHeader
        title="Webhook Management"
        subtitle="Outbound integrations delivered over signed HTTP webhooks."
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>
              <RefreshCw className="h-4 w-4" /> Refresh
            </button>
            <button type="button" className="btn-primary" onClick={openCreate}>
              <Plus className="h-4 w-4" /> New webhook
            </button>
          </>
        }
      />

      {loading ? (
        <Spinner label="Loading webhooks…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !endpoints || endpoints.items.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={<Globe className="h-7 w-7" />}
            title="No webhook endpoints"
            description="Create an endpoint to deliver events to an external public receiver."
          />
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Endpoint</th>
                    <th className="th">Events</th>
                    <th className="th">Secret</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {endpoints.items.map((e) => (
                    <tr key={e.id} className="hover:bg-slate-50">
                      <td className="td">
                        <p className="text-sm font-medium text-slate-700">{e.name}</p>
                        <p className="break-all font-mono text-xs text-slate-400">{e.target_url}</p>
                      </td>
                      <td className="td">
                        <span className="text-xs text-slate-500">
                          {e.subscribed_event_types.length} subscribed
                        </span>
                      </td>
                      <td className="td">
                        <span className="font-mono text-xs text-slate-500">{e.secret_masked}</span>
                      </td>
                      <td className="td">
                        <button
                          type="button"
                          disabled={toggling === e.id}
                          onClick={() => toggleEnable(e)}
                          className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                            e.enabled ? 'bg-brand-500' : 'bg-slate-300'
                          }`}
                          aria-label={e.enabled ? 'Disable webhook' : 'Enable webhook'}
                          aria-pressed={e.enabled}
                        >
                          <span
                            className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
                              e.enabled ? 'translate-x-6' : 'translate-x-1'
                            }`}
                          />
                        </button>
                        <span className="ml-2 text-xs text-slate-500">
                          {e.enabled ? 'Enabled' : 'Disabled'}
                        </span>
                      </td>
                      <td className="td">
                        <div className="flex items-center justify-end gap-2">
                          <button
                            type="button"
                            className="btn-secondary !px-2.5 !py-1 text-xs"
                            onClick={() => openDeliveries(e)}
                          >
                            Deliveries
                          </button>
                          <button
                            type="button"
                            className="btn-secondary !px-2.5 !py-1 text-xs"
                            onClick={() => openEdit(e)}
                            aria-label={`Edit ${e.name}`}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination page={endpoints} onPageChange={setPage} />
        </>
      )}

      {creating && formModal}
      {editing && formModal}

      {/* Deliveries modal */}
      {deliveriesFor && (
        <Modal
          title={`Deliveries — ${deliveriesFor.name}`}
          onClose={() => setDeliveriesFor(null)}
          wide
        >
          {deliveryLoading && !deliveries ? (
            <Spinner label="Loading deliveries…" />
          ) : !deliveries || deliveries.items.length === 0 ? (
            <EmptyState
              title="No deliveries yet"
              description="Deliveries are created when a subscribed event is processed."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="th">Event</th>
                      <th className="th">Status</th>
                      <th className="th">HTTP</th>
                      <th className="th">Attempts</th>
                      <th className="th">Last attempt</th>
                      <th className="th text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {deliveries.items.map((d) => (
                      <tr key={d.id} className="hover:bg-slate-50">
                        <td className="td font-mono text-xs text-slate-500">{d.event_id}</td>
                        <td className="td">
                          <Badge tone={deliveryStatusTone(d.status)}>{d.status}</Badge>
                        </td>
                        <td className="td">{d.http_status ?? '—'}</td>
                        <td className="td">{d.attempt_count}</td>
                        <td className="td text-slate-500">
                          {d.last_attempt_at ? formatDateTime(d.last_attempt_at) : '—'}
                        </td>
                        <td className="td text-right">
                          {(d.status === 'failed' || d.status === 'retrying') && (
                            <button
                              type="button"
                              className="btn-secondary !px-2.5 !py-1 text-xs"
                              onClick={() => retryDelivery(d.id)}
                              disabled={retrying === d.id}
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
              <Pagination page={deliveries} onPageChange={setDeliveryPage} />
            </>
          )}
        </Modal>
      )}
    </div>
  );
}
