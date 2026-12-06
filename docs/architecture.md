# FleetParts Operations Demo — Architecture

This document describes how the FleetParts demo is actually built. Every diagram
below reflects the code in this repository. Each section explains what happens,
which components are involved, where database transactions occur, what happens
when a step fails, and how duplicate processing is prevented.

> **Reading guide** — paths are relative to the repository root. Key files:
>
> - Backend entrypoint: `backend/app/main.py`
> - API routers: `backend/app/api/*`
> - Business logic: `backend/app/services/*`
> - Data models: `backend/app/models/*`
> - Config: `backend/app/core/config.py`
> - Database / sessions: `backend/app/database.py`

---

## 1. System context

```mermaid
graph LR
    subgraph User[Operator / Demo user]
        U[Browser]
    end

    U -->|HTTPS / HTTP, JSON| FE[React SPA
        Vite dev server :5173]
    FE -->|"proxied /api/*"| BE[FastAPI backend
        :8000]
    BE -->|SQLAlchemy| DB[(SQLite
        backend/fleetparts.db)]
    BE -->|signed HTTP| EXT[External webhook receiver
        public HTTPS only]
```

**What happens.** A browser loads the React single-page application from the
Vite dev server. All API calls go to `/api/...` on the Vite origin, which the
Vite dev server proxies to the FastAPI service on port 8000 (see
`frontend/vite.config.ts`). Keeping the browser on a single origin avoids CORS
and matches the backend's CORS allow-list. The backend reads/writes SQLite via
SQLAlchemy and may deliver signed webhooks to public external receivers.

**Components involved.** Browser (React app), Vite dev server, FastAPI app,
SQLite, external webhook receiver.

**Where transactions occur.** Only in the backend, against SQLite. The frontend
never touches the database.

**On failure.** If the backend is down, the proxy returns connection errors and
the React app surfaces them through its error/empty states. If the frontend is
down, nothing renders.

**Duplicate handling.** Not applicable at this level; the API is stateless
between requests (auth is per-request bearer token).

---

## 2. Component architecture

```mermaid
graph TD
    subgraph Main[backend/app]
        API[API layer
            api/* routers]
        CORE[Core
            config / security / logging / middleware]
        SRV[Services
            sales / inventory / events / workflows / webhooks]
        MOD[Models
            SQLAlchemy ORM]
        SCH[Schemas
            Pydantic]
    end

    API --> SRV
    API --> CORE
    SRV --> MOD
    SRV --> SCH
    API --> MOD
    CORE --> MOD

    DB[(SQLite)] --- MOD
    PROC[Background event processor
        services/event_processor.py] --> MOD
    PROC --> SRV
    API -->|trigger /process-batch| PROC
```

**What happens.** Requests enter through the FastAPI app (`main.py`), pass
through middleware (request context, security headers, body limit) and are
routed to an `api/*` router. Routers validate input with Pydantic schemas,
enforce authentication via `api/deps.py`, and delegate business rules to
`services/*`. Services use the ORM models and commit at the end of a request.
A background asyncio task runs the event processor, which is also triggerable
on demand via `POST /events/process-batch`.

**Components involved.** FastAPI, Pydantic, SQLAlchemy, middleware, services,
background processor.

**Where transactions occur.** In services and routers, via the SQLAlchemy
session obtained from the `get_db` dependency (`backend/app/database.py`).

**On failure.** Middleware masks unhandled exceptions (returns a generic 500,
logs details). Business validation errors become 4xx responses.

**Duplicate handling.** Guarded inside each service (e.g. idempotent workflow
executions, unique follow-up/notification keys, unique delivery rows) — see the
lifecycle sections below.

---

## 3. Main business data flow

```mermaid
graph LR
    C[Customer] -->|creates| SO[Sales order]
    SO -->|confirms| STOCK[Stock: deduct]
    STOCK --> MOV[Inventory movement ledger]
    SO --> EV[Event outbox]
    EV --> WF[Workflow engine]
    WF --> NOTIF[Notifications]
    WF --> FU[Follow-ups]
    WF --> ACT[Activity log]
    EV --> WH[Webhook deliveries]

    SU[Supplier] --> PO[Purchase order]
    PO -->|receive| STOCK2[Stock: add]
    STOCK2 --> MOV
    PO --> EV
    PO --> ACT
```

**What happens.** Customers and suppliers are master data. Sales orders move
from `pending → confirmed → fulfilled` (or cancelled), deducting stock on
confirmation and restoring it on cancellation. Purchase orders move from
`draft → ordered → partially_received → received` (or cancelled), adding stock
on receiving. Every stock change writes a row to the inventory movement ledger.
Every lifecycle step publishes an event into the outbox table in the same
transaction. The event processor then drives workflows (notifications,
follow-ups, activity) and webhook deliveries.

**Components involved.** CRM/supplier models, sales/procurement services,
inventory service, event outbox, workflow engine, webhook service.

**Where transactions occur.** Each business operation runs in one request-scoped
transaction (session from `get_db`). The business change and its event rows
commit together.

**On failure.** If a service raises, the transaction is rolled back by the
session lifecycle (the `db` dependency closes without commit). Side effects
(workflows/webhooks) run later; their failure never rolls back the already-
committed business change.

**Duplicate handling.** Stock changes are guarded by checking the movement
ledger for an existing movement of the same type for the same order (e.g.
`sale_confirmed`), so a repeated confirm cannot double-deduct.

---

## 4. Sales order lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: create (POST /sales)
    pending --> confirmed: PATCH status=confirmed
    pending --> cancelled: PATCH status=cancelled
    confirmed --> fulfilled: PATCH status=fulfilled
    confirmed --> cancelled: PATCH status=cancelled
    fulfilled --> [*]
    cancelled --> [*]
```

**What happens.**

1. **Create** (`POST /sales`, `api/sales.py`): validates the customer, prices
   each line server-side from the product's `unit_price`, computes the total,
   and writes the order as `pending` plus its `sales_order_items`. It logs an
   activity and publishes `sales.order_created` into the outbox. All in one
   transaction, committed once.
2. **Confirm** (`PATCH /sales/{id}/status` with `confirmed`): the service
   `confirm_order` validates stock for every line, then deducts stock exactly
   once (it checks whether a `sale_confirmed` movement already exists). For
   each line it records an inventory movement, publishes `stock_deducted`, and
   may publish `low_stock_detected`. It publishes `sales.order_confirmed` and
   sets the order to `confirmed`.
3. **Fulfil** (`fulfilled`): `fulfil_order` only flips the status and publishes
   `sales.order_fulfilled`; it never touches stock.
4. **Cancel** (`cancelled`): `cancel_order` restores stock exactly once **only**
   if the order had been confirmed (it checks for an existing `sale_cancelled`
   movement), records movement, publishes `stock_restored`, and publishes
   `sales.order_cancelled`.

**Components involved.** `services/sales.py`, `services/inventory.py`
(`record_movement`), `services/events.py` (`publish_event`,
`maybe_publish_low_stock`), routers `api/sales.py`.

**Where transactions occur.** The router calls the service then `db.commit()`
once. The status change, movements and events commit atomically.

**On failure.** Insufficient stock raises a 400 that rolls back the whole
transaction. Invalid transitions raise 400. If the commit itself fails, the
session closes and everything is discarded.

**Duplicate handling.** `_has_movement` guards stock deduction/restoration, so
sending the same `confirmed` task twice does not deduct twice. Pydantic status
validation prevents illegal transitions (e.g. `pending → fulfilled`).

---

## 5. Purchase order and stock-receiving lifecycle

```mermaid
stateDiagram-v2
    [*] --> draft: create (POST /purchase-orders)
    draft --> ordered: PATCH status=ordered
    draft --> cancelled: PATCH status=cancelled
    ordered --> partially_received: POST /receive (partial)
    ordered --> received: POST /receive (all)
    partially_received --> received: POST /receive (remaining)
    partially_received --> cancelled: PATCH status=cancelled
    received --> [*]
    cancelled --> [*]
```

**What happens.** Create a PO with lines (`POST /purchase-orders`), each with a
quantity and a unit price. A PO starts as `draft`. Moving it to `ordered`
publishes `purchase_order_ordered`. Receiving is only allowed on `ordered` or
`partially_received` orders. `POST /purchase-orders/{id}/receive` takes a list
of `{item_id, quantity}`; it validates that each received quantity is positive
and does not exceed the outstanding quantity, then for every line it records an
inventory movement (`purchase_received`), adds stock, publishes
`stock_received`, and may publish `low_stock_detected`. After receiving, the PO
status becomes `received` if all lines are fully received, otherwise
`partially_received`, and the matching procurement event is published.

**Components involved.** `api/purchase_orders.py`, `services/inventory.py`,
`services/events.py`, models `purchase_order.py`.

**Where transactions occur.** All validation happens before any mutation; the
actual movement/status/event writes are committed once at the end. If validation
fails, nothing is mutated and the 400 returns.

**On failure.** An over-receive or a negative/zero quantity raises 400 and rolls
back. Receiving on a cancelled or draft order raises 400.

**Duplicate handling.** `received_quantity` is cumulative and bounded by
`quantity`; the validation rejects any receive that would exceed outstanding
quantity, so duplicate receipts cannot over-add stock.

---

## 6. Event / outbox processing lifecycle

```mermaid
sequenceDiagram
    participant B as Business service
    participant T as DB transaction
    participant O as events table (outbox)
    participant P as Event processor
    participant W as Workflow engine
    participant H as Webhook service

    B->>T: mutate business data
    B->>O: publish_event(...) same session
    B->>T: commit (business change + event together)
    loop poll (PROCESSOR_POLL_SECONDS)
        P->>O: claim pending/retrying batch (status=processing, locked_at)
        alt stale lock recovered
            P->>O: reset locked > stale threshold to pending
        end
        P->>W: run_workflow for matching enabled workflow
        P->>H: ensure_deliveries_for_event
        P->>O: mark processed (or failed/retrying)
    end
```

**What happens.** Business services create an `Event` row in the **same**
session/transaction as the business change (`services/events.py`). Because both
commit together, an event is never written without its business change and never
lost if the process crashes between the two operations. A background asyncio
loop (`services/event_processor.py`, or the manual `POST /events/process-batch`
endpoint) claims a bounded batch of `pending`/`retrying` events, marks them
`processing` with a `locked_at` timestamp, runs matching enabled workflows, then
creates webhook delivery rows, and finally marks each event `processed`.

**Components involved.** Outbox `events` table, `process_batch`, `processor_loop`,
workflow engine, webhook service.

**Where transactions occur.** The original business transaction commits the
event. Processing then opens its own session and commits per event.

**On failure.**

- If a handler raises, `process_event` catches it, rolls back the processing
  session, and applies the retry policy: it increments `retry_count`; if
  retries remain it schedules `next_retry_at` using the backoff schedule
  (`[5, 15, 60]` seconds) and sets status `retrying`; otherwise it marks the
  event `failed`. A failed **processing** never rolls back the already-committed
  business change.
- If the process crashes mid-processing, the event is left in `processing`. On
  the next batch, `recover_stale_processing` resets any event whose `locked_at`
  is older than `PROCESSOR_STALE_SECONDS` (default 120s) back to `pending` so it
  is processed again.

**Duplicate handling.** The system is **at-least-once**: an event may be handed
to handlers more than once after a crash/retry. Handlers are idempotent:
workflow executions are unique per `(workflow_id, event_id)`, follow-ups and
notifications use dedupe keys, and webhook deliveries are unique per
`(endpoint, event)`. Duplicate processing is therefore safe.

---

## 7. Workflow execution flow

```mermaid
graph TD
    E[Event] --> M{Enabled workflow with
        matching trigger_event_type?}
    M -->|no| SKIP[skip]
    M -->|yes| GX[get_or_create_execution
        unique workflow_id + event_id]
    GX --> R{Already succeeded?}
    R -->|yes| DONE[done - idempotent]
    R -->|no| RUN[run ordered steps]
    RUN --> S1[create_followup]
    RUN --> S2[create_notification]
    RUN --> S3[log_activity]
    RUN --> S4[evaluate_condition]
    S1 --> ST[record WorkflowExecutionStep]
    S2 --> ST
    S3 --> ST
    S4 --> ST
    ST --> X{All steps ok?}
    X -->|yes| OK[execution succeeded]
    X -->|no| FAIL[execution failed]
```

**What happens.** During processing, the engine loads all enabled workflows whose
`trigger_event_type` equals the event's type. For each, `run_workflow`
(`services/workflows.py`) loads or creates a `WorkflowExecution` keyed by
`(workflow_id, event_id)`. Each step in `workflow.config` is executed in order
and recorded as a `WorkflowExecutionStep`. Step types are restricted to a fixed,
safe set (`create_followup`, `create_notification`, `log_activity`,
`evaluate_condition`); definitions are validated against an explicit schema, so
no arbitrary code runs.

**Components involved.** `AutomationWorkflow`, `WorkflowExecution`,
`WorkflowExecutionStep` models, `services/workflows.py`, notification/follow-up
services.

**Where transactions occur.** In the processor's session; the execution and its
steps are committed with the event's `processed` status.

**On failure.** If a step raises, the step row and the execution are marked
`failed` with the error; the event itself is retried per the retry policy. On a
later retry, `run_workflow` re-runs the failed execution (it resets a previously
`failed` execution and its child step statuses).

**Duplicate handling.** The unique `(workflow_id, event_id)` constraint and the
`succeeded` short-circuit prevent the same workflow from executing twice for the
same event. Individual side effects are further guarded by dedupe keys (e.g. a
follow-up is not created twice for the same event/date, and notifications carry a
`dedupe_key`).

---

## 8. Webhook delivery and retry lifecycle

```mermaid
graph TD
    E[Event processed] --> CD[ensure_deliveries_for_event
        create delivery rows]
    CD --> UQ{Unique endpoint+event?}
    UQ -->|already exists| SKIP[skip - no duplicate]
    UQ -->|new| DEL[attempt_delivery]
    DEL --> SIG[Build HMAC-SHA256 over timestamp.body]
    SIG --> HTTP[POST to public HTTPS endpoint]
    HTTP --> OK{2xx?}
    OK -->|yes| DONE[delivery delivered]
    OK -->|no| R{attempt_count < max?}
    R -->|yes| RETRY[status retrying, next_retry_at=+5s]
    R -->|no| FAILED[status failed]
```

**What happens.** When an event is processed, `ensure_deliveries_for_event`
creates a `WebhookDelivery` row for every enabled endpoint subscribed to that
event type. `attempt_delivery` builds the payload and signs it with HMAC-SHA256
using the endpoint's per-endpoint secret, sending `X-FleetParts-Signature`,
`X-FleetParts-Timestamp`, and `X-FleetParts-Event-ID` headers. Deliveries use a
short timeout (`WEBHOOK_TIMEOUT_SECONDS`). A 2xx marks the delivery `delivered`;
otherwise it is retried up to `WEBHOOK_MAX_ATTEMPTS` and then marked `failed`.
The API exposes a manual retry endpoint `POST /webhooks/deliveries/{id}/retry`.

**Security.** Target URLs are validated at creation/update time by
`validate_webhook_url`: only `http`/`https` are allowed, and the hostname is
resolved and rejected if it points at a loopback, private, link-local,
multicast, reserved, unspecified, CGNAT (`100.64/10`), or IPv4-mapped address.
Redirects are not followed. Secrets are never returned by any endpoint — only a
masked hint (`••••••••<last4>`) is exposed.

**Components involved.** `WebhookEndpoint`, `WebhookDelivery` models,
`services/webhooks.py`, `api/webhooks.py`.

**Where transactions occur.** Delivery rows are created in the processor's event
transaction. Each HTTP attempt uses its own session and commits the delivery
state.

**On failure.** Non-2xx responses and network errors are caught, recorded on the
delivery, and handled by the retry/`failed` logic above. A failure never rolls
back the event itself (the event is already `processed`).

**Duplicate handling.** The unique `(webhook_endpoint_id, event_id)` constraint
and the existence check in `ensure_deliveries_for_event` guarantee exactly one
delivery record per endpoint per event, even if the event is processed again.

---

## 9. Authentication flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant A as FastAPI
    participant DB as SQLite

    U->>F: submit username/password
    F->>A: POST /auth/login (rate-limited)
    A->>DB: look up user by username
    A->>A: verify_password (PBKDF2-SHA256)
    A->>A: create signed JWT (HS256, sub=user id, exp)
    A-->>F: 200 {access_token}
    F->>F: store token
    F->>A: GET /api/... with Authorization: Bearer <token>
    A->>A: decode + validate JWT, load user
    A-->>F: authorized response / 401
```

**What happens.** `POST /auth/login` is rate-limited (sliding window keyed by
client + path). It looks up the user, verifies the password with PBKDF2-HMAC-
SHA256 (`services/security.py` `verify_password`), and on success returns a JWT
signed with HS256 whose `sub` is the user id and whose `exp` is set from
`ACCESS_TOKEN_EXPIRE_MINUTES`. The frontend stores the token and sends it as a
Bearer token. `api/deps.py` (`get_current_user`) is wired as a dependency on
every protected router; it decodes the token, loads the user, and rejects
missing/invalid/expired tokens or inactive users with 401.

**Components involved.** `api/auth.py`, `api/deps.py`, `core/security.py`, the
`users` table, and the frontend auth hook/axios interceptor
(`frontend/src/services/api.ts`).

**Where transactions occur.** Only the login read query touches the database.

**On failure.** Wrong credentials → 401; rate limit exceeded → 429; missing/
expired/malformed token → 401. The frontend axios interceptor clears the token
and redirects to `/login` on a 401.

**Duplicate handling.** N/A. This is a demo-only mechanism, not a production
identity system (see `docs/engineering-decisions.md`).

---

## 10. Database relationship overview

```mermaid
erDiagram
    users ||--o{ events : ""
    customers ||--o{ sales_orders : "creates"
    sales_orders ||--o{ sales_order_items : "has"
    products ||--o{ sales_order_items : "referenced"
    suppliers ||--o{ purchase_orders : "supplies"
    purchase_orders ||--o{ purchase_order_items : "has"
    products ||--o{ purchase_order_items : "referenced"
    products ||--o{ inventory_movements : "ledger"
    customers ||--o{ follow_ups : "has"
    automation_workflows ||--o{ workflow_executions : "runs"
    workflow_executions ||--o{ workflow_execution_steps : "steps"
    webhook_endpoints ||--o{ webhook_deliveries : "delivers"
    events ||--o{ workflow_executions : "triggers"
    events ||--o{ webhook_deliveries : "fan-out"
```

**What happens.** This is the core relational model (see `backend/app/models/*`).
`users` is the single demo account. Sales and purchase orders are headers with
child line-item tables; both reference `products`. Stock changes always append a
row to `inventory_movements`. The outbox `events` table is written alongside
business changes and drives `workflow_executions` (and their steps) and
`webhook_deliveries`. Notifications are independent rows produced by workflow
steps.

**Unique constraints that enforce idempotency.**

- `users.username` — unique
- `products.sku` — unique
- `sales_orders.order_number`, `purchase_orders.po_number` — unique
- `workflow_executions (workflow_id, event_id)` — unique
- `webhook_deliveries (webhook_endpoint_id, event_id)` — unique
- `notifications.dedupe_key` — unique

**Where transactions occur.** All tables live in one SQLite database; the
migration `backend/migrations/versions/60543a34fc28_initial_schema.py` creates
them and their indexes.

**On failure / duplicate handling.** The unique constraints above are the last
line of defense against duplicates in the at-least-once processing model.
