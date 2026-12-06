# FleetParts Operations Demo — API Documentation

This is a human-readable companion to the auto-generated OpenAPI schema. It
documents only endpoints that actually exist in this repository.

## URLs

| Item | Value |
|------|-------|
| Backend base URL | `http://127.0.0.1:8000` |
| Frontend API base (via Vite proxy) | `/api` on `http://localhost:5173` |
| Swagger UI | `http://127.0.0.1:8000/docs` |
| ReDoc | `http://127.0.0.1:8000/redoc` |
| OpenAPI JSON | `http://127.0.0.1:8000/openapi.json` |

> Verified: `GET /docs` returns 200 and renders the Swagger UI with no console
> errors or failed requests.

## Authentication

All endpoints except `/health*` and `/auth/login` require an HTTP Bearer token:

```
Authorization: Bearer <access_token>
```

Get a token:

```http
POST /auth/login
Content-Type: application/json

{"username": "admin", "password": "demo123"}
```

Response:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user": {"id": 1, "username": "admin", "full_name": "FleetParts Demo Admin", "email": "admin@fleetparts.demo", "is_active": true}
}
```

Pass it in the `Authorization` header for every other request. On a missing,
invalid, or expired token the API returns `401`.

---

## Endpoint groups

### system (public)
| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | App name + status |
| GET | `/health/live` | Liveness probe (process up) |
| GET | `/health/ready` | Readiness probe (DB reachable) |

### auth (public except `/me`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/login` | Login (rate-limited) → token |
| GET | `/auth/me` | Current user |

### customers
| Method | Path | Description |
|--------|------|-------------|
| GET | `/customers` | List (search/filter, paginated) |
| POST | `/customers` | Create |
| GET | `/customers/{customer_id}` | Detail |
| PUT | `/customers/{customer_id}` | Update |
| DELETE | `/customers/{customer_id}` | Delete (204) |

### products
| Method | Path | Description |
|--------|------|-------------|
| GET | `/products/categories` | Distinct categories |
| GET | `/products` | List (filter/paginated) |
| POST | `/products` | Create |
| GET | `/products/{product_id}` | Detail |
| PUT | `/products/{product_id}` | Update |
| DELETE | `/products/{product_id}` | Delete (204) |

### inventory
| Method | Path | Description |
|--------|------|-------------|
| GET | `/inventory/summary` | Stock summary by category |
| GET | `/inventory/movements` | Movement ledger (filter by `movement_type` / `product_id`, paginated) |

### sales
| Method | Path | Description |
|--------|------|-------------|
| GET | `/sales` | List (filter by `status`, paginated) |
| POST | `/sales` | Create order |
| GET | `/sales/{order_id}` | Detail |
| PATCH | `/sales/{order_id}/status` | `confirmed` / `fulfilled` / `cancelled` |

### suppliers
| Method | Path | Description |
|--------|------|-------------|
| GET | `/suppliers` | List |
| POST | `/suppliers` | Create |
| GET | `/suppliers/{supplier_id}` | Detail |
| PUT | `/suppliers/{supplier_id}` | Update |
| DELETE | `/suppliers/{supplier_id}` | Delete (204) |

### purchase-orders
| Method | Path | Description |
|--------|------|-------------|
| GET | `/purchase-orders` | List (filter by `status`/`supplier_id`) |
| POST | `/purchase-orders` | Create |
| GET | `/purchase-orders/{po_id}` | Detail |
| PATCH | `/purchase-orders/{po_id}/status` | `ordered` / `cancelled` |
| POST | `/purchase-orders/{po_id}/receive` | Receive stock (partial or full) |

### follow-ups
| Method | Path | Description |
|--------|------|-------------|
| GET | `/follow-ups` | List |
| POST | `/follow-ups` | Create |
| GET | `/follow-ups/{follow_up_id}` | Detail |
| PUT | `/follow-ups/{follow_up_id}` | Update |
| POST | `/follow-ups/{follow_up_id}/complete` | Complete |
| POST | `/follow-ups/{follow_up_id}/cancel` | Cancel |

### activity
| Method | Path | Description |
|--------|------|-------------|
| GET | `/activity` | Activity log (paginated) |

### dashboard
| Method | Path | Description |
|--------|------|-------------|
| GET | `/dashboard/metrics` | Dashboard metrics |

### events (outbox)
| Method | Path | Description |
|--------|------|-------------|
| GET | `/events` | List (filter by `type`/`status`, paginated) |
| GET | `/events/stats` | Counts by status + workflow metrics |
| GET | `/events/{event_id}` | Detail (payload, status, retries) |
| POST | `/events/{event_id}/retry` | Reset failed/retrying → pending |
| POST | `/events/process-batch` | Run one processing batch |

### workflows
| Method | Path | Description |
|--------|------|-------------|
| GET | `/workflows` | List |
| GET | `/workflows/{workflow_id}` | Detail |
| PATCH | `/workflows/{workflow_id}` | Enable/disable (`{"enabled": true}`) |
| GET | `/workflows/{workflow_id}/executions` | Executions for a workflow |
| GET | `/workflows/executions/{execution_id}` | Execution detail incl. steps |

### notifications
| Method | Path | Description |
|--------|------|-------------|
| GET | `/notifications` | List (filter by `category`/`read`) |
| GET | `/notifications/unread-count` | `{"count": n}` |
| GET | `/notifications/{notification_id}` | Detail |
| PATCH | `/notifications/{notification_id}` | Mark read (`{"is_read": true}`) |
| POST | `/notifications/read-all` | Mark all read → `{"updated": n}` |

### webhooks
| Method | Path | Description |
|--------|------|-------------|
| GET | `/webhooks` | List endpoints (secrets masked) |
| POST | `/webhooks` | Create endpoint (validates URL, generates secret) |
| PATCH | `/webhooks/{webhook_id}` | Update (enable/disable, URL, event types) |
| GET | `/webhooks/{webhook_id}/deliveries` | Delivery history |
| POST | `/webhooks/deliveries/{delivery_id}/retry` | Retry a delivery |

---

## Pagination

List endpoints return a consistent shape:

```json
{
  "items": [ ... ],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "pages": 5
}
```

Query parameters used: `page` (≥1), `page_size` (1–100, default 20).

---

## Example request/response

Create a sales order:

```http
POST /sales
Authorization: Bearer <token>
Content-Type: application/json

{
  "customer_id": 1,
  "items": [{"product_id": 1, "quantity": 2}]
}
```

Response (`201`):

```json
{
  "id": 11,
  "order_number": "FP-00011",
  "customer_id": 1,
  "customer_name": "Ramesh Kumar",
  "status": "pending",
  "total_amount": 900.0,
  "created_at": "2026-12-06T12:00:00Z",
  "items": [
    {"id": 21, "product_id": 1, "product_name": "Oil Filter OF-601", "sku": "FP-OIL-001", "quantity": 2, "unit_price": 450.0, "line_total": 900.0}
  ]
}
```

> The total is computed server-side from `product.unit_price`; client-supplied
> prices are ignored. Confirm with `PATCH /sales/{id}/status` `{"status": "confirmed"}`.

---

## Notes

- All business mutation endpoints publish events into the outbox in the same
  transaction (see `docs/architecture.md`).
- Webhook secrets are never returned — only `secret_masked`.
- Authentication is demo-only; see `docs/engineering-decisions.md` §auth.
