# FleetParts Operations Demo

A full-stack, fictional spare-parts management application built as a technical
portfolio piece. **FleetParts** is an independently developed demonstration of a
commercial operations system, **not** the production application of Satish
Motors or any other real business. Every customer, order, product, supplier,
credential, and business record in this project is **synthetic**.

> **Project status:** Milestones 1–4 complete. Backend suite (98 tests), Alembic
> migration tests (3), frontend TypeScript type-check, and frontend production
> build all pass. Browser-based manual verification and screenshots are **still
> pending** (see [Screenshots](#5-screenshots) and `docs/demo-script.md`).

---

## 1. Project description

FleetParts is a single application that covers the day-to-day operations of a
commercial vehicle spare-parts business: customer CRM, product/inventory
management, sales orders, suppliers, purchase orders, stock receiving, an
inventory movement ledger, and customer follow-ups — plus an **event-driven
automation layer** (transactional outbox, workflow engine, notification center,
and secure webhooks).

It is built to demonstrate engineering depth: layered backend architecture,
database transactions and migrations, idempotent event processing, security
hardening, and a substantial automated test suite.

---

## 2. Problem statement

A parts dealer juggles many moving pieces:

- **Sales** need stock availability and a clear order lifecycle (pending →
  confirmed → fulfilled / cancelled), with stock deducted exactly once.
- **Procurement** needs purchase orders and a receiving flow that adds stock
  without over-receiving.
- **Inventory** needs a trustworthy, auditable stock ledger, not just a current
  number.
- **Operations** want to react automatically — notify the sales team when an
  order is placed, create a follow-up when it is confirmed, alert on low stock,
  and ping external systems — **without** losing side effects when something
  crashes.

FleetParts addresses these problems in a single, runnable, well-tested codebase.

---

## 3. Business context (fictional demo data)

The bundled seed (`backend/scripts/seed.py`) populates the app with fully
fictional data:

- **1 demo user** (`admin` / `demo123`).
- **15 customers** with invented Indian names and `+91 90000 000xx` demo phone
  numbers.
- **30 products** across categories (Oil Filters, Brake Liners, Clutch Plates,
  Air Filters, Suspension, Bearings) with prices, stock, and reorder thresholds.
- **6 suppliers**, **5 purchase orders** (draft/ordered/partially_received/
  received/cancelled), **10 sales orders**, inventory movements, follow-ups,
  activities, **4 predefined automation workflows**, sample notifications, and
  event/outbox rows.

Names, numbers, and addresses are clearly made-up; no real business data is used.

---

## 4. Key capabilities

- **Authentication & dashboard** — login with hashed passwords and signed bearer
  tokens; a metrics dashboard with inventory-by-category, monthly-sales charts,
  and recent order panels.
- **CRM** — customer list/search/filter/create/edit/delete/detail, plus follow-up
  management (create, edit, complete, cancel).
- **Inventory & products** — SKU, category, vehicle compatibility, pricing, stock
  levels, reorder thresholds, low-stock indicators.
- **Sales order lifecycle** — create with multiple products (server-side
  pricing), confirm (stock deducts exactly once), fulfil, cancel (stock restores
  exactly once); no double-deduct, no negative stock.
- **Suppliers & procurement** — supplier management and purchase orders with the
  workflow draft → ordered → partially_received → received / cancelled.
- **Stock receiving** — partial or complete receipt against a PO, updating stock
  and the ledger together.
- **Inventory movement ledger** — append-only history with type/product filters.
- **Event-driven automation** — transactional outbox, background processor with
  retry/backoff and stale-lock recovery, declarative workflow engine, notification
  center.
- **Webhook management** — HMAC-SHA256 signed deliveries, SSRF-protected URL
  validation, delivery history and manual retry.
- **Engineering quality** — Alembic migrations, structured JSON logging, security
  headers, request body limits, rate limiting, production-mode config validation,
  and a 98-test backend suite.

---

## 5. Screenshots

> **Placeholders.** No screenshots have been captured yet. The exact targets and
> capture steps are in **[docs/demo-script.md](docs/demo-script.md)**.

Planned captures: login · dashboard · customers · inventory · sales order
lifecycle · purchase-order receiving · inventory movement history · automation
dashboard · event explorer · workflow management · notification center · webhook
management.

---

## 6. Technology stack

Exact versions from the project manifests (`backend/requirements.txt`,
`frontend/package.json`):

| Layer             | Technology (version)                                                    |
| ----------------- | ----------------------------------------------------------------------- |
| Backend framework | Python 3.10+ · FastAPI 0.115.6 · uvicorn[standard] 0.32.1               |
| Data              | SQLAlchemy 2.0.36 · SQLite · Pydantic 2.10.4 · pydantic-settings 2.7.0  |
| Auth              | PyJWT 2.10.1 (HS256) · PBKDF2-HMAC-SHA256 (stdlib)                      |
| Migrations        | Alembic (via SQLAlchemy)                                                |
| Tests             | pytest 8.3.4 · httpx 0.28.1                                             |
| Frontend          | React ^18.3.1 · TypeScript ^5.6.3 · Vite ^5.4.11 · Tailwind CSS ^3.4.15 |
| Frontend libs     | React Router ^6.28.0 · Axios ^1.7.7 · lucide-react ^0.453.0             |

---

## 7. Architecture overview

Two processes, one database:

```
┌───────────────────────────────┐
│ Browser (React SPA)           │   http://localhost:5173
│ pages under /, /sales, /automation, ...
└──────────────┬────────────────┘
               │ /api/* (proxied by Vite → :8000)
┌──────────────▼────────────────┐
│ FastAPI backend (:8000)       │
│  api/  routers (auth, CRUD,   │
│        events, workflows,      │
│        webhooks, notifications)│
│  services/ business rules      │
│  core/ config, security,       │
│        logging, middleware     │
└──────────────┬────────────────┘
               │ SQLAlchemy
┌──────────────▼────────────────┐
│ SQLite (backend/fleetparts.db) │
│  + background event processor  │
└───────────────────────────────┘
```

The frontend calls the backend through `/api/*`, which the Vite dev server
proxies to FastAPI on `http://127.0.0.1:8000` — keeping the browser on a single
origin and matching the backend's CORS allow-list.

---

## 8. Architecture diagram (Mermaid)

```mermaid
graph TD
    subgraph Frontend[React SPA - Vite :5173]
        UI[Pages + shared components]
    end

    subgraph Backend[FastAPI backend :8000]
        MID[Middleware: request context / security headers / body limit]
        ROUTERS[API routers]
        SRV[Services: sales, purchase-orders, inventory, events, workflows, webhooks]
        CORE[Core: config, security, logging]
        PROC[Background event processor loop]
    end

    DB[(SQLite)]

    UI -->|/api/*| ROUTERS
    ROUTERS --> MID
    ROUTERS --> SRV
    SRV --> CORE
    SRV --> DB
    PROC --> DB
    PROC --> SRV
    ROUTERS -->|POST /events/process-batch| PROC
```

---

## 9. Backend architecture

The backend is a modular monolith: one FastAPI app with clearly separated layers.

```
backend/
  app/
    main.py            # app factory, middleware wiring, background loop startup
    api/               # HTTP routers (auth, customers, products, sales, ...)
    services/          # business rules (sales, inventory, events, workflows, webhooks)
    models/            # SQLAlchemy ORM models
    schemas/           # Pydantic request/response schemas
    core/              # config, security, logging, middleware, pagination
    database.py        # engine + get_db session dependency
  migrations/          # Alembic revisions
  tests/               # pytest suite
  scripts/seed.py      # synthetic seed data
```

- **Request flow.** Middleware (`RequestContextMiddleware`, `SecurityHeadersMiddleware`,
  `BodyLimitMiddleware`, CORS) wraps every request. Each router depends on
  `get_current_user` (auth) and `get_db` (session). Routers validate input with Pydantic
  and delegate to services, which commit once at the end.
- **Business logic** lives in `services/*`: `sales.py`, `purchase_orders.py`,
  `inventory.py` (movement ledger), `events.py`/`event_processor.py` (outbox),
  `workflows.py`, `webhooks.py`, `notifications.py`, `follow_ups.py`.
- **Background processor.** `main.py` starts an asyncio loop that drains the outbox;
  it is also triggerable on demand via `POST /events/process-batch`.
- **Config.** `core/config.py` centralizes settings (env-driven) and validates them;
  production mode refuses placeholder secrets.

## 10. Frontend architecture

The frontend is a React + TypeScript single-page application built with Vite and
styled with Tailwind CSS.

- **Routing** (`frontend/src/App.tsx`): `/`, `/customers`, `/products`, `/sales`,
  `/suppliers`, `/purchase-orders`, `/follow-ups`, `/activity`, `/inventory/movements`,
  `/notifications`, and the automation pages `/automation` (+ `/events`, `/workflows`,
  `/webhooks`).
- **Data access** (`frontend/src/services/api.ts`): a thin Axios wrapper with the
  bearer-token interceptor (it clears the token and redirects to `/login` on a 401).
- **Components/pages** under `frontend/src/pages` and `frontend/src/components`; the
  layout shell is `components/Layout.tsx`.
- **Dev proxy** (`frontend/vite.config.ts`): `/api/*` is proxied by Vite to the
  backend on `http://127.0.0.1:8000`, so the browser stays on one origin and the
  backend CORS allow-list matches.

## 11. Database design overview

Single SQLite database (`backend/fleetparts.db`); schema versioned by Alembic
(`backend/migrations/versions/60543a34fc28_initial_schema.py`). Core tables:

- **Master data:** `users`, `customers`, `suppliers`, `products`.
- **Orders:** `sales_orders` + `sales_order_items`; `purchase_orders` +
  `purchase_order_items`.
- **Inventory:** `inventory_movements` — an append-only ledger of every stock change
  (type, signed delta, before/after quantities, ref to the source order).
- **Automation:** `events` (outbox), `automation_workflows`,
  `workflow_executions`, `workflow_execution_steps`, `notifications`.
- **Webhooks:** `webhook_endpoints`, `webhook_deliveries`.
- **CRM:** `follow_ups`, `activity`.

Uniqueness is the backstop for idempotency: `workflow_executions (workflow_id, event_id)`,
`webhook_deliveries (webhook_endpoint_id, event_id)`, `notifications.dedupe_key`,
`products.sku`, order/PO numbers, and `users.username` are all unique. See
`docs/architecture.md` §10 for the relationship diagram.

## 12. Event-driven automation architecture

Business actions publish events into a **transactional outbox** in the same database
transaction as the change (`services/events.py`). A background processor
(`services/event_processor.py`) drains pending events with bounded batches, marks them
`processing` (with a `locked_at` timestamp), runs matching enabled workflows, creates
webhook delivery rows, then marks them `processed`. Failures follow a backoff/retry
schedule (`[5, 15, 60]`s, max 3) and stale `processing` locks are reset to `pending`
after 120s. The model is **at-least-once**; consumers are idempotent. See
`docs/architecture.md` §6–7 and §12–13 of `docs/interview-preparation.md`.

## 13. Webhook security explanation

- **HMAC-SHA256 signatures.** Each delivery is signed over `timestamp.body` with a
  per-endpoint secret (`services/webhooks.py`, `sign_payload`); headers
  `X-FleetParts-Signature`, `X-FleetParts-Timestamp`, `X-FleetParts-Event-ID` are sent.
  The timestamp lets receivers reject replays.
- **SSRF protection.** `validate_webhook_url` allows only `http`/`https`, rejects
  `localhost`/`lvh.me` directly, resolves hostnames, and rejects loopback, private,
  link-local, multicast, reserved, unspecified, CGNAT, and IPv4-mapped addresses.
  Redirects are not followed and a short timeout applies.
- **Secrets are masked** — the API never returns a webhook secret, only a masked hint.
- **Retries.** Non-2xx / network failures retry up to `WEBHOOK_MAX_ATTEMPTS` (3),
  then are marked `failed`; a manual retry endpoint is available. See
  `docs/architecture.md` §8.

## 14. Authentication and authorization

- **Login** (`POST /auth/login`, rate-limited to 20/min): verifies the password with
  PBKDF2-HMAC-SHA256 (100,000 iterations, salted, timing-safe compare) and returns a
  JWT signed with HS256 (`sub` = user id, `exp` = 12h).
- **Authorization** is enforced at the router level: every business router declares
  `dependencies=[Depends(get_current_user)]`, so FastAPI resolves auth before any
  endpoint. There is a single demo user; there is no role-based access control
  (documented as a limitation). See `docs/architecture.md` §9.

## 15. API documentation and endpoint overview

FastAPI auto-generates OpenAPI documentation:

| Doc          | URL                                  |
| ------------ | ------------------------------------ |
| Swagger UI   | `http://127.0.0.1:8000/docs`         |
| ReDoc        | `http://127.0.0.1:8000/redoc`        |
| OpenAPI JSON | `http://127.0.0.1:8000/openapi.json` |

All endpoints except `/health*` and `/auth/login` require `Authorization: Bearer <token>`.
Main groups: auth, customers, products, inventory, sales, suppliers, purchase-orders,
follow-ups, activity, dashboard, events (outbox), workflows, notifications, webhooks.
A human-readable endpoint reference (with example payloads) is in
**[docs/api.md](docs/api.md)**.

## 16. Local installation instructions

Prerequisites: Python 3.10+ and Node.js 18+.

```powershell
# Terminal 1 — backend
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\seed.py                  # seed synthetic demo data (rerun-safe)
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

## 17. Environment configuration

Settings are defined in `backend/app/core/config.py` (Pydantic Settings) and read from
environment variables plus an optional `.env` file (see `backend/env.example`).
Notable variables:

- `DATABASE_URL` — defaults to `sqlite:///backend/fleetparts.db`.
- `SECRET_KEY` — JWT signing key; in development it falls back to a clearly-labeled
  placeholder. In `ENVIRONMENT=production` the app refuses to start unless `SECRET_KEY`
  is a strong (>32 chars) non-placeholder value and `DEBUG=false`.
- `CORS_ORIGINS` / `FRONTEND_ORIGIN` — frontend origins.
- Automation knobs: `EVENT_MAX_RETRIES`, `EVENT_RETRY_SCHEDULE`,
  `PROCESSOR_BATCH_SIZE`, `PROCESSOR_POLL_SECONDS`, `PROCESSOR_STALE_SECONDS`,
  `PROCESSOR_ENABLED`, `WEBHOOK_TIMEOUT_SECONDS`, `WEBHOOK_MAX_ATTEMPTS`.
- Abuse protection: `MAX_REQUEST_BODY_BYTES`, `LOGIN_RATE_LIMIT_PER_MINUTE`,
  `WEBHOOK_RATE_LIMIT_PER_MINUTE`.

## 18. Database migration instructions

Alembic is configured via `backend/alembic.ini` and `backend/migrations/env.py` (wired
to `Base.metadata`).

```powershell
cd backend
# Apply all migrations (creates/updates the schema)
alembic upgrade head

# After changing a model, generate a new revision, then review it
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

Migration tests (`backend/tests/test_m4_migrations.py`) verify that the initial schema
applies cleanly to a throwaway database and that offline SQL emits valid statements.

---

## 19. Demo login instructions

After seeding, log in with the demo account:

| Field    | Value     |
| -------- | --------- |
| Username | `admin`   |
| Password | `demo123` |

The seed (`backend/scripts/seed.py`) creates 15 customers, 30 products, 6 suppliers,
5 purchase orders, 10 sales orders, inventory movements, follow-ups, activity rows,
4 predefined automation workflows, and sample notifications — all synthetic.

## 20. Backend test commands

```powershell
cd backend
python -m pytest -q
```

The suite runs against a throwaway `test_fleetparts.db` (created/emptied per test by
`tests/conftest.py`) — it never touches the dev database. It covers auth, CRUD,
inventory, sales/PO lifecycles (no double-deduct, no negative stock), M3 automation
(events, workflows, notifications, webhooks, SSRF, secrets), M4 engineering (config,
health, headers, rate limiting, error masking) and migrations
(`test_m4_migrations.py`). Current result: **98 passed**.

## 21. Frontend test/build commands

```powershell
cd frontend
npm install
npm run typecheck   # tsc --noEmit
npm run build       # tsc && vite build
```

Both currently pass. (There is no frontend unit-test suite yet — see Known limitations.)

## 22. Security considerations

- **JWT** algorithm is pinned to HS256; tokens carry `exp` (12h) and are validated on
  every protected route.
- **Passwords** are hashed with PBKDF2-HMAC-SHA256 (100k iterations, salt, timing-safe
  compare); plaintext is never stored or logged.
- **Webhooks** are HMAC-SHA256 signed, secrets are masked/never returned, and target
  URLs are SSRF-validated against non-public addresses; redirects are not followed.
- **Abuse protection** — in-memory rate limiting on login and webhook operations,
  request body limit (1 MB), and security headers middleware.
- **Production-mode config validation** refuses placeholder `SECRET_KEY` and forces
  `DEBUG=false` in `ENVIRONMENT=production`.
- **Structured JSON logging** omits credentials, tokens, secrets, and payloads.
- **CORS** allow-list defaults to the local dev frontend only.

## 23. Engineering decisions and trade-offs

Ten decisions are written up with context, trade-offs, and scale considerations in
**[docs/engineering-decisions.md](docs/engineering-decisions.md)**: FastAPI and
SQLAlchemy choice, SQLite for the local demo, the database-backed transactional outbox,
at-least-once processing, workflow idempotency, HMAC webhook signing, SSRF protection,
the single-process rate limiter, and the modular-monolith structure.

## 24. Known limitations

Documented honestly in `docs/engineering-decisions.md` (and §25 of
`docs/interview-preparation.md`):

- **Demo-only authentication** — one account; no roles, refresh tokens, multi-tenancy,
  or production identity.
- **SQLite** — single-writer; not for high concurrency.
- **Single-process** event processor and rate limiter (in-memory state).
- **Webhooks require public destinations** for live demos (SSRF guard rejects private
  hosts).
- **Restricted automation** — the workflow step schema is intentionally small.
- **At-least-once** — exactly-once is not claimed; idempotency is the mitigation.
- **Offset pagination**; no cursor, no frontend unit tests, no CI/CD pipeline in-repo.
- **Browser-based manual verification and screenshots are still pending.**

## 25. Future improvements

- Move the outbox processor to a dedicated worker (and event to PostgreSQL) to scale
  independently.
- Move rate limiting to a shared store (e.g. Redis) and add per-account limits.
- Add refresh tokens, roles/permissions, and a real identity provider.
- Add cursor pagination, frontend tests, and a CI/CD pipeline.
- Capture the actual screenshots described in `docs/demo-script.md`.

## 26. Project status

Milestones 1–4 are complete. Verified as of this milestone:

- Backend test suite: **98 passed** (includes Alembic migration tests).
- Frontend: TypeScript type-check passes; production build passes.
- OpenAPI/Swagger UI (`/docs`) verified live with no console errors or failed requests.
- Repository hygiene: no real business data, no secrets, no local DB files tracked
  (all `*.db` are gitignored).

**Remaining:** browser-based manual walkthrough and screenshots (see
`docs/demo-script.md`). The app is a portfolio demonstration — it is not deployed and
contains no production data.
