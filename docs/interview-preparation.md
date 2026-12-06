# FleetParts Operations Demo — Interview Preparation

Detailed technical explanations tied to the actual code, so you can defend the
project honestly in interviews. For each topic:

- **Simple explanation** — a one-paragraph mental model.
- **How it's implemented here** — what the repository actually does.
- **Relevant files** — paths to point at.
- **Interview question / answer / follow-up** — realistic and code-grounded.

Do not claim production deployment, real customers, or metrics that don't exist.

---

## 1. Overall system architecture

**Simple explanation.** Two processes: a React SPA that talks to a FastAPI
backend, which owns a SQLite database and runs a background event processor.
The backend is a modular monolith: clear `api/` (HTTP), `services/` (business
rules), `models/` (ORM), and `core/` (config/security) layers.

**How it's implemented.** `backend/app/main.py` builds the FastAPI app, wires
middleware, and starts the event-processor background loop. Routers
(`backend/app/api/*`) depend on `get_current_user` for auth and delegate to
services. Data lives in one SQLite file; the frontend proxies `/api` to port
8000 (`frontend/vite.config.ts`).

**Relevant files.** `backend/app/main.py`, `backend/app/api/*`, `backend/app/database.py`,
`frontend/src/App.tsx`, `frontend/vite.config.ts`.

**Q: How would you explain this system to a non-technical stakeholder?**
**A.** "It's a browser-based app for managing spare parts: sales, inventory,
suppliers, and automation. A React interface calls a Python API that reads and
writes a local database. When something important happens — like confirming an
order — the system records it and automatically triggers follow-up actions like
notifications and webhooks."

**Follow-up: Why a monolith instead of microservices?** Because all the business
flow needs atomic transactions across sales, inventory, and events; a single
database makes that trivial. The code is layered so bounded contexts could be
extracted later, but microservices would add distributed-transaction complexity
for no benefit at this scale.

---

## 2. FastAPI request lifecycle

**Simple explanation.** An HTTP request is handled by Starlette (FastAPI's
framework): middleware runs first, the route matches, dependencies resolve,
the endpoint runs, and a response (with serialization) is returned.

**How it's implemented.** In `backend/app/main.py`, three custom middlewares are
added in order: `RequestContextMiddleware` (correlation id), `SecurityHeadersMiddleware`,
`BodyLimitMiddleware`, then CORS. `get_db` yields a SQLAlchemy session per request
and closes it in a `finally`. Pydantic schemas validate the body/query params,
and the response is serialized back through the `response_model`.

**Relevant files.** `backend/app/main.py`, `backend/app/core/middleware.py`,
`backend/app/database.py`, `backend/app/schemas/*`.

**Q: What happens between the browser sending a request and the endpoint running?**
**A.** Starlette builds a request object. Middleware wraps the call — request
context sets a correlation id, security headers and body limits are applied, CORS
checks the origin. Then routing matches the path to an endpoint; FastAPI resolves
dependencies (DB session, current user, query params), validates the body with
Pydantic, and calls the endpoint. The returned value is serialized to JSON and
the response goes back through the middleware.

**Follow-up: What's the downside of the synchronous SQLAlchemy here?** The
endpoints are `def` (sync) and run in a threadpool, which is fine for this load.
The async background processor is separate. For very high concurrency you'd want
an async driver.

---

## 3. SQLAlchemy session management

**Simple explanation.** A "session" is a unit of work talking to the database.
Open one per request, use it, and close it — never leak it across requests.

**How it's implemented.** `get_db` in `backend/app/database.py` creates a
`SessionLocal()` session, `yield`s it to the endpoint, and closes it in a
`finally`. Because autoflush is off and autocommit is off, the caller decides
when to `commit()`; if the request fails before commit, closing the session rolls
back silently.

**Relevant files.** `backend/app/database.py`, `backend/app/api/*` (the `db:
Annotated[Session, Depends(get_db)]` argument).

**Q: Why do you use a dependency to get the session?**
**A.** It guarantees one session per request and that it is always closed, even
on exceptions. It also makes testing easy: tests override `get_db` with a
test database session.

**Follow-up: What happens if an endpoint forgets to commit?** The changes are
rolled back at session close, so the write is lost — a silent no-op. That's why
each mutation path calls `db.commit()` explicitly.

---

## 4. Database relationships and transactions

**Simple explanation.** Orders have child line items; orders reference customers
and suppliers; products own a movement ledger; workflow executions reference
events. Because everything is in one database, a transaction can cover multiple
related writes.

**How it's implemented.** See `backend/app/models/*` — e.g. `SalesOrder.items`
is a relationship with `cascade="all, delete-orphan"`, so deleting an order deletes
its items. `SalesOrderItem.product` and `order` are many-to-one. The outbox
`Event`, `WorkflowExecution`, and `WebhookDelivery` rows are written in the same
transaction as the business change.

**Relevant files.** `backend/app/models/sales_order.py`, `purchase_order.py`,
`inventory_movement.py`, `automation.py`, `webhook.py`.

**Q: Where do you use transactions, and why does it matter here?**
**A.** In services like `confirm_order`, I change the order status, update stock,
write inventory movements, and insert event rows — all in one session, committed
once. If any step fails, the whole thing rolls back, so the database never has a
deducted stock with no matching order confirmation, or an event without its
business change.

**Follow-up: What about the outbox — does it use the same transaction?** Yes.
`publish_event` adds an `Event` row to the same session, and the caller's single
`commit()` commits both the business change and the event atomically.

---

## 5. Authentication and JWT

**Simple explanation.** The user logs in once and gets a signed token; every
later request sends that token, and the server trusts it because it's signed.

**How it's implemented.** `POST /auth/login` verifies credentials and returns a
JWT signed with HS256, with `sub` = user id and an `exp` claim
(`core/security.py`). The frontend stores it and sends `Authorization: Bearer
<token>`; `api/deps.py` decodes it and loads the user.

**Relevant files.** `backend/app/core/security.py`, `backend/app/api/auth.py`,
`backend/app/api/deps.py`, `frontend/src/services/api.ts`.

**Q: Why JWT rather than a server-side session?**
**A.** The token is self-contained and stateless — the server can verify it
without a session store, which makes it easy to scale horizontally. The trade-off
is that you can't revoke a token before it expires without extra infrastructure.

**Follow-up: What's in the token, and why is HS256 pinned?** The payload has
`sub` (user id), `iat`, and `exp`. The algorithm is pinned to HS256 in config so
a `alg=none` or asymmetric downgrade attack is rejected.

---

## 6. Password hashing

**Simple explanation.** Never store plaintext passwords. Store a salted, slow
hash and compare hashes on login.

**How it's implemented.** `hash_password` uses PBKDF2-HMAC-SHA256 with 100,000
iterations and a random 16-byte hex salt, stored as `pbkdf2_sha256$salt$digest`.
`verify_password` recomputes and compares with `secrets.compare_digest`
(timing-safe).

**Relevant files.** `backend/app/core/security.py`.

**Q: Why PBKDF2 with 100k iterations?**
**A.** It's a deliberately slow, key-stretching KDF, so brute-forcing a stolen
hash is expensive. The salt means identical passwords hash differently, and
`compare_digest` avoids timing side channels.

**Follow-up: Is this production-grade?** No — it's a demonstration. A production
system should use a purpose-built library (e.g. Argon2) with proper parameters,
plus measures like account lockout and breach detection. This is documented as a
demo-only mechanism.

---

## 7. Authorization

**Simple explanation.** Authentication proves _who_ you are; authorization
decides _what_ you may do.

**How it's implemented.** There is a single demo user. `get_current_user` is a
FastAPI dependency on every protected router, so every endpoint in those routers
silently requires a valid bearer token. There is no per-role matrix (see
limitations).

**Relevant files.** `backend/app/api/deps.py`, and the `dependencies=[Depends(get_current_user)]`
on each router.

**Q: How is authorization enforced in this app?**
**A.** At the router level: each business router declares
`dependencies=[Depends(get_current_user)]`, so FastAPI runs auth before any
endpoint in that router. The dependency returns the user or raises 401.

**Follow-up: What's missing?** Role-based access control. There's a single demo
account, so fine-grained roles/permissions are not implemented — that's a known
limitation, not a feature.

---

## 8. Sales order lifecycle

**Simple explanation.** An order goes `pending → confirmed → fulfilled` and can
be cancelled from pending or confirmed. Stock is deducted once on confirmation
and restored once on cancellation.

**How it's implemented.** `services/sales.py` defines `SALES_TRANSITIONS` for
valid transitions. `confirm_order` validates stock, then deducts using
`record_movement`, but only if a `sale_confirmed` movement doesn't already exist
(`_has_movement`). `cancel_order` restores only if stock had been deducted and
not already restored. Fulfilment never touches stock.

**Relevant files.** `backend/app/services/sales.py`, `backend/app/services/inventory.py`,
`backend/app/api/sales.py`.

**Q: How do you prevent double-deducting stock if a confirm is sent twice?**
**A.** Before deducting, I check the inventory movement ledger for an existing
`sale_confirmed` movement for that order (`_has_movement`). If it exists, I skip
the deduction. The status transition is also validated, so a second confirm
against an already-confirmed order is rejected.

**Follow-up: What events fire?** Confirmation publishes `sales.order_confirmed`
plus a `inventory.stock_deducted` per line (and possibly `low_stock_detected`);
cancellation publishes `sales.order_cancelled` and `inventory.stock_restored`.
These drive the automation layer.

---

## 9. Purchase order lifecycle

**Simple explanation.** A PO starts as `draft`, moves to `ordered`, and stock is
received against it — partially or fully — via a dedicated receive action.

**How it's implemented.** `api/purchase_orders.py` enforces transitions with
`PO_TRANSITIONS`. `POST /purchase-orders/{id}/receive` validates that each
`{item_id, quantity}` is positive and ≤ the outstanding quantity, then writes a
`purchase_received` inventory movement, adds stock, and republishes low-stock
checks. After receiving, the PO becomes `received` (all lines) or
`partially_received` (some lines).

**Relevant files.** `backend/app/api/purchase_orders.py`, `backend/app/services/inventory.py`,
`backend/app/models/purchase_order.py`.

**Q: What stops you from receiving more than you ordered?**
**A.** Each line tracks `received_quantity`; the endpoint computes `outstanding =
quantity - received_quantity` and rejects any receive above it. So duplicate or
excessive receives can't inflate stock.

**Follow-up: What events does receiving publish?** `inventory.stock_received`
per line, plus `procurement.purchase_order_received` (all) or
`purchase_order_partially_received` (partial).

---

## 10. Inventory movement ledger

**Simple explanation.** Every stock change is an immutable, append-only row:
which product, signed delta, before/after quantities, and a reference to what
caused it.

**How it's implemented.** `services/inventory.py` `record_movement` updates the
product's `quantity` and adds an `InventoryMovement` row in the same session. It
rejects changes that would drive stock negative. References (`ref_type`/`ref_id`)
link movements to the order/PO that caused them.

**Relevant files.** `backend/app/services/inventory.py`, `backend/app/models/inventory_movement.py`,
`backend/app/api/inventory_movements.py`.

**Q: Why keep a movement ledger instead of just storing current stock?**
**A.** It gives an auditable history and enables reconciliation — you can always
explain how a product's quantity got to its current value and roll forward from a
known state. It also serves as the guard for idempotent stock operations.

**Follow-up: Where is the ledger used to prevent double-application?** In the
sales service: `_has_movement` checks for an existing `sale_confirmed` or
`sale_cancelled` movement before deducting/restoring.

---

## 11. Event-driven architecture

**Simple explanation.** Instead of calling side effects inline, a business action
writes an event; a processor later reacts to it. This decouples the action from
its consequences.

**How it's implemented.** Services call `publish_event(...)` to append an `Event`
row to the same transaction. A background loop (`processor_loop`) or the manual
`POST /events/process-batch` endpoint drains pending events and runs workflow +
webhook handlers.

**Relevant files.** `backend/app/services/events.py`, `backend/app/services/event_processor.py`,
`backend/app/api/events.py`.

**Q: What does the event-driven design buy you here?**
**A.** The sender doesn't have to know about all the side effects (notifications,
webhooks, follow-ups). New reactions can be added by registering new handlers or
workflows without touching the business code, and the event log is inspectable
and replayable.

**Follow-up: What's the ordering guarantee?** Events are processed in
`created_at` order within a batch, but there is no strict global ordering across
crashes/retries — consumers must not assume it.

---

## 12. Transactional outbox pattern

**Simple explanation.** Write the event in the same database transaction as the
business change, so the event and the change commit or fail together — you never
lose an event or emit one without its cause.

**How it's implemented.** `publish_event` adds an `Event` row to the same session
as the business mutation; the service calls `db.commit()` once for both. The
processor later reads pending events.

**Relevant files.** `backend/app/services/events.py`, `backend/app/models/event.py`,
`backend/app/services/event_processor.py`.

**Q: Why not just call the webhook/notification code inline after saving?**
**A.** If the process crashed between saving and sending, the side effect would be
lost forever — or, if you sent first, you could notify about a change that never
committed. The outbox makes the event durable with the business data, so no
side effect is lost, and it avoids distributed transactions.

**Follow-up: What's the cost?** You need a processor to drain the table, events
can accumulate if it's down, and consumers must be idempotent because delivery is
at-least-once.

---

## 13. At-least-once delivery

**Simple explanation.** A message may be delivered more than once (e.g. after a
crash mid-processing). You therefore design consumers to tolerate seeing the same
event twice.

**How it's implemented.** The processor claims a batch by setting status
`processing` with `locked_at`. If the process dies, `recover_stale_processing`
resets stale locks to `pending`, so the event is processed again. Failure applies
a backoff/retry schedule, and after max attempts the event is marked `failed`.
Consumers are idempotent.

**Relevant files.** `backend/app/services/event_processor.py`, `backend/app/models/event.py`.

**Q: How does the system guarantee no double effects if an event is reprocessed?**
**A.** It doesn't claim exactly-once. Everything that reacts is idempotent:
workflow executions are unique per `(workflow_id, event_id)`, notifications use a
`dedupe_key`, follow-ups check for existing rows, and webhook deliveries are
unique per `(endpoint, event)`. So reprocessing is safe.

**Follow-up: What does the stale-lock recovery do?** If an event has been stuck
in `processing` longer than `PROCESSOR_STALE_SECONDS`, it's assumed the process
that claimed it died, so it's reset to `pending` to be handled again.

---

## 14. Idempotency

**Simple explanation.** An operation is idempotent if doing it twice has the same
effect as doing it once.

**How it's implemented.** Unique constraints in the DB (`workflow_executions
(workflow_id, event_id)`, `webhook_deliveries (webhook_endpoint_id, event_id)`,
`notifications.dedupe_key`) plus existence checks in code (follow-ups, stock
movements).

**Relevant files.** `backend/app/models/automation.py`, `backend/app/models/webhook.py`,
`backend/app/models/notification.py`, `backend/app/services/workflows.py`.

**Q: Give an example of idempotency in this codebase.**
**A.** Running a workflow for the same event twice: `get_or_create_execution`
finds the existing `WorkflowExecution` and returns early if it already succeeded.
Similarly, `ensure_deliveries_for_event` skips creating a delivery row that
already exists for that endpoint+event.

**Follow-up: Why is idempotency essential here?** Because delivery is at-least-
once, reprocessing is guaranteed to happen sometimes; without idempotency the
system would create duplicate follow-ups, notifications, and webhook
deliveries.

---

## 15. Workflow execution

**Simple explanation.** A workflow is a named list of safe steps triggered by an
event type. When a matching event is processed, the engine runs the steps and
records each one.

**How it's implemented.** `AutomationWorkflow` stores a validated `config` list.
`run_workflow` creates/loads a `WorkflowExecution` per `(workflow_id, event_id)`
and runs each step, recording a `WorkflowExecutionStep` with status and
input/output summaries. Step types are restricted to `create_followup`,
`create_notification`, `log_activity`, `evaluate_condition`; definitions are
validated against `STEP_SCHEMA` — no arbitrary code runs.

**Relevant files.** `backend/app/services/workflows.py`, `backend/app/models/automation.py`,
`backend/app/api/workflows.py`.

**Q: Why is the step schema restricted?**
**A.** To keep the engine safe and declarative. Only a fixed set of step types is
allowed, and configuration is validated up front, so there is no arbitrary
code execution or injection surface.

**Follow-up: What happens if a step fails?** The step row and the execution are
marked `failed` with the error; the event is retried per the retry policy. On
retry, the failed execution is reset and re-run.

---

## 16. Webhook delivery

**Simple explanation.** When an event is processed, the system can notify an
external system by POSTing the event payload to a registered URL.

**How it's implemented.** `ensure_deliveries_for_event` creates a `WebhookDelivery`
row for each enabled, subscribed endpoint. `attempt_delivery` POSTs the payload
with HMAC signature headers and a timeout. A 2xx marks it `delivered`; otherwise
it's retried up to `WEBHOOK_MAX_ATTEMPTS` and then `failed`. Delivery history and
manual retry are exposed via `api/webhooks.py`.

**Relevant files.** `backend/app/services/webhooks.py`, `backend/app/api/webhooks.py`,
`backend/app/models/webhook.py`.

**Q: How does a webhook delivery actually work end to end?**
**A.** The event processor creates a pending delivery row. `attempt_delivery`
builds a payload (event id, type, version, timestamp, aggregate, payload), signs
it, POSTs it to the endpoint URL, and records the HTTP status. Non-2xx responses
trigger the retry/`failed` logic.

**Follow-up: What if the receiver is down?** The attempt fails, is recorded, and
the delivery is retried up to the max attempts; after that it's marked `failed`
and you can retry manually from the UI.

---

## 17. HMAC-SHA256

**Simple explanation.** A shared secret is combined with the message to produce a
signature; the receiver recomputes it to verify authenticity and integrity.

**How it's implemented.** `sign_payload` computes `HMAC-SHA256(secret,
timestamp + "." + body)`. The `X-FleetParts-Signature`,
`X-FleetParts-Timestamp`, and `X-FleetParts-Event-ID` headers are sent with every
delivery. Each endpoint has its own random secret (`secrets.token_urlsafe(32)`),
never returned by the API (only a masked hint).

**Relevant files.** `backend/app/services/webhooks.py`.

**Q: Why include the timestamp in the HMAC input?**
**A.** So the receiver can verify freshness and reject replay attacks — the
same signed body replayed later would have a stale timestamp.

**Follow-up: How should a receiver verify the signature?** Recompute HMAC-SHA256
over the received timestamp and body using the shared secret, compare with a
constant-time compare, and reject if the timestamp is too old.

---

## 18. SSRF prevention

**Simple explanation.** SSRF is when an attacker tricks a server into making
requests to internal addresses. Webhooks are a classic vector because they make
outbound requests to user-supplied URLs.

**How it's implemented.** `validate_webhook_url` rejects non-http/https schemes,
rejects `localhost`/`lvh.me` without resolution, and resolves the hostname and
rejects any address that is loopback, private, link-local, multicast, reserved,
unspecified, CGNAT (`100.64/10`), or IPv4-mapped. Redirects aren't followed, and
a short timeout is enforced.

**Relevant files.** `backend/app/services/webhooks.py` (`validate_webhook_url`,
`_is_blocked_ip`).

**Q: Explain how the webhook URL validation blocks SSRF.**
**A.** When you create an endpoint, I validate the scheme, then resolve the
hostname with `getaddrinfo` and classify every returned address. Private,
loopback, link-local, CGNAT, and mapped addresses are rejected, so the endpoint
cannot target localhost or internal network hosts. I also don't follow redirects,
so a public URL can't redirect to an internal address.

**Follow-up: Could a DNS rebinding attack bypass this?** Possibly, because the
resolution happens at create time, not at request time. At larger scale I'd pin
the resolved IP at delivery time and re-validate — that's a documented limitation.

---

## 19. Retry policies and failure recovery

**Simple explanation.** Failures are retried a bounded number of times with
backoff; if they keep failing, they're parked as `failed` and can be retried
manually.

**How it's implemented.** Events: `_mark_failed` increments `retry_count`,
schedules `next_retry_at` using `EVENT_RETRY_SCHEDULE = [5, 15, 60]` seconds,
and after `EVENT_MAX_RETRIES` marks `failed`. Stale `processing` locks are
recovered by `recover_stale_processing`. Deliveries: `WEBHOOK_MAX_ATTEMPTS`
with a 5-second retry, then `failed` (manual retry via API).

**Relevant files.** `backend/app/services/event_processor.py`, `backend/app/services/webhooks.py`,
`backend/app/core/config.py`.

**Q: How do you make sure a crashed event eventually gets processed?**
**A.** Two mechanisms: the retry schedule (with backoff and a cap) reschedules
failures, and stale-lock recovery resets events that a dead process left in
`processing` back to `pending` so they're picked up again.

**Follow-up: What happens after max retries?** The event is marked `failed` with
its last error captured. It's not retried automatically anymore, but the UI and
the `POST /events/{id}/retry` endpoint let you reset it manually.

---

## 20. Database migrations

**Simple explanation.** Migrations version the schema so changes are applied
predictably and reproducibly across environments.

**How it's implemented.** Alembic is configured in `backend/alembic.ini` and
`backend/migrations/env.py`, wired to `Base.metadata`. The initial revision
`60543a34fc28_initial_schema.py` creates every table and its indexes.
`backend/tests/test_m4_migrations.py` verifies the migration applies to a
throwaway DB and that offline SQL mode emits valid SQL.

**Relevant files.** `backend/migrations/*`, `backend/alembic.ini`,
`backend/tests/test_m4_migrations.py`.

**Q: How would you add a new column to a table here?**
**A.** With Alembic: `alembic revision --autogenerate -m "add column"` after
changing the model, review the generated migration, then `alembic upgrade head`.
The migration tests run in CI against a temporary database.

**Follow-up: Why do you test migrations against a temp DB?** Because SQLite
files carry state; testing against a scratch database (`tempfile`) proves the
migration produces the expected schema without touching the dev data.

---

## 21. Structured logging

**Simple explanation.** Logs are machine-readable JSON with a consistent schema,
plus a correlation id so you can trace all lines from one request.

**How it's implemented.** `core/logging.py` installs a `JsonFormatter` on the
root logger. `RequestContextMiddleware` sets a `request_id_var` (from
`X-Request-ID` or a generated id) that every record includes. Sensitive data —
passwords, tokens, webhook secrets, payloads — is never logged.

**Relevant files.** `backend/app/core/logging.py`, `backend/app/core/middleware.py`.

**Q: Why structured logging, and what does the correlation id do?**
**A.** JSON logs are greppable and parseable by tooling. The correlation id links
every log line from a single request, which makes debugging a multi-step failure
much easier.

**Follow-up: What do you deliberately avoid logging?** Credentials, access
tokens, webhook secrets, and sensitive business payloads — the log schema only
includes safe structured extras.

---

## 22. Rate limiting

**Simple explanation.** Limit how many requests a client can make in a time
window to blunt abuse (e.g. brute-force login attempts).

**How it's implemented.** `RateLimiter` in `core/middleware.py` is a fixed-per-
minute sliding window keyed by `client + path`, held in memory. It's applied to
login (`LOGIN_RATE_LIMIT_PER_MINUTE`) and webhook operations
(`WEBHOOK_RATE_LIMIT_PER_MINUTE`); exceeding it returns 429.

**Relevant files.** `backend/app/core/middleware.py`, `backend/app/api/auth.py`.

**Q: How does the rate limiter work and what are its limits?**
**A.** It keeps a deque of timestamps per key; on each request it drops expired
timestamps and rejects if the window is full. It's in-memory and single-process,
which is fine for this demo but not for a multi-instance deployment.

**Follow-up: What would you change for production?** Move the state to a shared
store like Redis so it's consistent across workers/instances, and consider
per-account limits in addition to per-IP.

---

## 23. API pagination

**Simple explanation.** List endpoints return results in pages rather than all
rows at once, so responses stay bounded.

**How it's implemented.** `api/pagination.py` builds a consistent envelope:
`{"items": [...], "total", "page", "page_size", "pages"}`. Routers accept `page`
(≥1) and `page_size` (1–100, default 20) and apply `.offset().limit()`.

**Relevant files.** `backend/app/api/pagination.py`, and each list router
(e.g. `backend/app/api/sales.py`).

**Q: Why a consistent pagination envelope?**
**A.** So the frontend can render the same table/pager component everywhere and
so clients can compute pagination (total pages) from one shape instead of parsing
custom response formats per endpoint.

**Follow-up: What's the limitation?** Offset pagination is fine for this scale.
For very large or frequently changing datasets you'd switch to cursor-based
pagination.

---

## 24. Testing strategy

**Simple explanation.** The backend is covered by pytest integration tests that
exercise the real app over a test database; the frontend has TypeScript type-check
and a production build.

**How it's implemented.** `backend/tests/conftest.py` creates a throwaway SQLite
DB, overrides `get_db`, seeds a demo user, and provides auth headers.
`backend/tests/*` cover auth, CRUD, inventory, sales/PO lifecycles (including
no-double-deduct / no-negative-stock), M3 automation (events, workflows,
notifications, webhooks, SSRF, secrets), and M4 engineering (config, health,
headers, rate limiting, error masking, migrations). Frontend: `npm run typecheck`
and `npm run build` (`frontend/package.json`).

**Relevant files.** `backend/tests/*`, `frontend/package.json`.

**Q: How do you test without touching real data?**
**A.** `conftest.py` builds a fresh SQLite database per test (`drop_all` +
`create_all`), overrides the `get_db` dependency, and uses a test client. The
migration tests use a `tempfile` database, never the dev DB.

**Follow-up: What is NOT covered?** Browser-based UI testing and manual visual
verification are still pending; the frontend checks are type-check and build only.

---

## 25. Known architectural limitations

Be honest about these; each is documented in `docs/engineering-decisions.md`.

1. **Demo-only auth** — a single account, PBKDF2 + JWT, but no roles, refresh
   tokens, multi-tenancy, or production identity.
2. **SQLite** — single-writer, not for high concurrency; the `check_same_thread=False`
   and in-process processor settings reflect demo scope.
3. **Single-process processor & rate limiter** — state is in memory and doesn't
   scale across workers/instances.
4. **Webhooks are strict** (public destinations only), so live local demos need
   a public endpoint or the test suite.
5. **No arbitrary automation** — the workflow step schema is intentionally
   restricted; adding new event/step types means editing the seed and validation
   schema.
6. **At-least-once** — exactly-once is not claimed; idempotency is the
   mitigation.
7. **Offset pagination, no cursor**; **no frontend tests**; **no CI/CD pipeline**
   configured in this repo.

**Relevant files.** `docs/engineering-decisions.md`, `docs/architecture.md`.

**Q: What would you not change and why?** Keep the outbox and at-least-once +
idempotency model — it's the most defensible part of the architecture. The main
scale changes are moving the processor to a dedicated worker, switching to
PostgreSQL, and moving rate limiting to a shared store.
