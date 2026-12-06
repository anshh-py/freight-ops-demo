# FleetParts Operations Demo — Script & Screenshot Plan

This document has two parts:

1. A **screenshot plan** listing every screen to capture for the portfolio, with
   exact steps to run the app and capture each one.
2. A **5–7 minute demo script** for interviews or demo videos.

All data used is synthetic (see `backend/scripts/seed.py`). No real business data
is involved. **No screenshots have been captured yet**; the placeholders below
must be filled by actually running the app.

---

## 0. How to run the app (for capture)

```powershell
# Terminal 1 — backend
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\seed.py                 # seeds synthetic data (rerun-safe)
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** and log in with `admin` / `demo123`.

---

## 1. Screenshot plan

Capture each of the following. A clean, consistent window size (e.g. 1440×900)
makes the portfolio look professional. The login screen is the only one that
should show the login form.

| # | Target | Where to go | What to capture |
|---|--------|-------------|-----------------|
| 1 | Login | `http://localhost:5173/login` | The login form (username/password fields). |
| 2 | Dashboard | `/` | Metrics, inventory-by-category and monthly-sales charts, recent sales/PO panels. |
| 3 | Customer management | `/customers` | The paginated customer list with search/filter. |
| 4 | Inventory | `/products` | Product list with SKU, category, price, stock, low-stock indicators. |
| 5 | Sales order lifecycle | `/sales` then open an order | The sales list, then an order detail showing status and line items. |
| 6 | Purchase order receiving | `/purchase-orders` then open a PO | The PO detail with status and the "receive" flow. |
| 7 | Inventory movement history | `/inventory/movements` | The movement ledger filtered by type. |
| 8 | Automation dashboard | `/automation` | Event/workflow metrics, recent events, failures, process-batch trigger. |
| 9 | Event explorer | `/automation/events` | Event list with type/status filters and the payload viewer. |
| 10 | Workflow management | `/automation/workflows` | Workflow list, enable/disable, and an execution with steps. |
| 11 | Notification center | `/notifications` | Notifications list with unread state and mark-read actions. |
| 12 | Webhook management | `/automation/webhooks` | Webhook endpoints (masked secrets) and delivery history. |

**Capture instructions.** Use your OS screenshot tool (Windows `Win+Shift+S`,
macOS `Cmd+Shift+4`, or a browser extension). For consistency, capture the whole
viewport. Do **not** edit the images to add fake data.

> Screenshots are **placeholders until actually captured**. The README's
> Screenshots section references this plan.

---

## 2. Demo script (5–7 minutes)

### 0:00 – 0:30 — Introduction & problem statement
> "FleetParts is a fictional spare-parts management app I built to demonstrate a
> full-stack business application: sales, procurement, inventory, and event-driven
> automation, all in one system. All data is synthetic."

### 0:30 – 1:30 — Login and dashboard
Log in with `admin` / `demo123`. Point out the dashboard: live metrics,
inventory by category, monthly sales, recent sales/POs.

### 1:30 – 2:30 — Customer and inventory operations
Open Customers (`/customers`): show search/filter. Open Products (`/products`):
show SKUs, categories, low-stock highlights.

### 2:30 – 3:30 — Sales and procurement workflows
Create or open a sales order; confirm it (stock deducts) and note the order
status. Then open a purchase order and receive stock, showing the inventory
movement ledger update.

### 3:30 – 4:30 — Event-driven automation
Open the Automation dashboard (`/automation`) and Event explorer
(`/automation/events`): show that confirming an order produced a `sales.order_confirmed`
event, that a workflow ran, and that a notification/follow-up was created.

### 4:30 – 5:15 — Notifications and webhook behavior
Open Notifications (`/notifications`): show unread count and marking read. Open
Webhooks (`/automation/webhooks`): show a webhook endpoint with its masked secret
and delivery history (note SSRF URL validation, HMAC signing, retries).

### 5:15 – 6:15 — Architecture and engineering highlights
Briefly walk the architecture: FastAPI + React, transactional outbox on SQLite,
at-least-once processing with idempotency, webhook HMAC/SSRF protection, Alembic
migrations, structured logging, rate limiting. Mention the 98 passing backend
tests and frontend type-check/build.

### 6:15 – 7:00 — Known limitations
Be honest: demo-only auth (not production identity); SQLite single-writer; the
rate limiter and event processor are single-process; webhooks require public
destinations for live demos; browser-based manual verification is still pending.

---

## 3. Rules for the demo

- Use **synthetic data only** — never a real customer, supplier, or credential.
- Do **not** claim production usage, user counts, uptime, or revenue impact —
  none of these exist.
- Do **not** claim browser screenshots or manual testing that were not performed.
- If a screen/feature is not captured yet, say so explicitly.
