# FleetParts Operations Demo — Engineering Decision Records

This file records the significant technical decisions behind the FleetParts demo,
why they were made, their trade-offs, and what would change at larger scale. It
is written honestly: limitations are called limitations, not features.

Each entry follows the same shape: **Context → Decision → Advantages →
Trade-offs → What might change at larger scale.**

---

## 1. Why FastAPI was selected

**Context.** We needed an async-capable Python web framework that is fast to
develop, has first-class request validation, and auto-generates OpenAPI docs —
important because the OpenAPI schema is itself a deliverable for the demo.

**Decision.** Use FastAPI (`backend/requirements.txt` pins `fastapi==0.115.6`)
with Pydantic models for validation and auto-generated Swagger UI / ReDoc.

**Advantages.** Automatic OpenAPI docs at `/docs` and `/redoc`; Pydantic
validation of request/response payloads with almost no boilerplate; dependency
injection makes the `get_db` session and `get_current_user` auth wiring clean and
testable; async support (used by the background event-processor loop).

**Trade-offs.** FastAPI's async support is great for I/O, but the SQLAlchemy
(ORM) work in this project is synchronous; that is fine for a local demo and is
not a performance problem at this scale.

**At larger scale.** You would likely introduce an async SQL driver (or an async
ORM layer), add a task queue (Celery/ARQ) to replace the in-process processing
loop, and split the single app into deployable services or at least a
horizontally-scalable worker tier.

---

## 2. Why SQLAlchemy was selected

**Context.** The data layer needs an ORM with clear models, relationship
navigation, and support for Alembic migrations so the schema is versioned.

**Decision.** Use SQLAlchemy 2.0 (declarative models, `backend/app/models/*`),
with sessions provided by the `get_db` dependency in `backend/app/database.py`.

**Advantages.** Clear, declarative models that double as documentation;
relationship loading (e.g. eager-loaded customer/order/supplier/items) keeps
serialization simple; the same ORM works with SQLite for the demo and can be
pointed at PostgreSQL later; Alembic integrates directly via
`Base.metadata` (`backend/migrations/env.py`).

**Trade-offs.** ORM auto-generated queries can hide the actual SQL; eager
loading must be chosen carefully to avoid N+1 queries. Both are acceptable for a
demo but are things a reviewer should be able to discuss.

**At larger scale.** Add connection pooling, a real database (e.g. PostgreSQL),
tune loading strategies per endpoint, and consider read replicas.

---

## 3. Why SQLite is used in the local demo

**Context.** The demo must run with zero configuration on a developer machine and
in CI. There is no production deployment.

**Decision.** Use a file-backed SQLite database (`backend/fleetparts.db`, default
`DATABASE_URL` in `backend/app/core/config.py`).

**Advantages.** Zero-setup local storage; runs out of the box; easy to inspect;
the whole database lives in one file, which is convenient for a demo.

**Trade-offs.** SQLite is single-writer and not built for high concurrency; the
in-process event processor and the `check_same_thread=False` settings are only
appropriate for a low-traffic single-process demo. It is not a production
database.

**At larger scale.** Move to PostgreSQL. The code mostly supports this because
the ORM and migrations are database-agnostic, but lock contention and multi-
worker processing would need real attention.

---

## 4. Why a database-backed outbox was chosen

**Context.** Business actions (e.g. confirming a sales order) also need to
trigger side effects (notifications, follow-ups, webhooks). The classic risk is
that you either write the event and then crash before committing the business
change (losing the event), or you commit the business change and then crash
before writing the event (losing the side effect).

**Decision.** Use the transactional outbox pattern: the `events` table
(`backend/app/models/event.py`) is written in the **same** transaction as the
business change via `publish_event` (`backend/app/services/events.py`), and the
caller commits once.

**Advantages.** Atomicity: the business change and its event commit together, so
no event is lost and no event exists without its business change. It requires no
external message broker (Kafka/RabbitMQ), which keeps the demo self-contained. It
is inspectable — the event explorer UI shows every event with status and retry
state.

**Trade-offs.** The outbox is only as good as the processor that drains it; if
the processor is down, events accumulate. There is no broker-provided ordering or
deduplication — ordering is by `created_at` and duplicates are the consumer's
responsibility. This is a real operational cost.

**At larger scale.** Move the outbox drain to a dedicated worker process (or a
message broker) so processing is decoupled from the API process and can scale
independently. The `events` table and its status columns already support a
polling worker.

---

## 5. At-least-once processing, not exactly-once delivery

**Context.** When processing can fail or the process can crash, a message can be
processed more than once. Exactly-once semantics in a distributed system are
extremely hard and generally not actually "exactly-once" end-to-end.

**Decision.** Adopt **at-least-once** semantics and make every consumer
idempotent. This is documented in `backend/app/services/event_processor.py` and
enforced by unique constraints / dedupe keys (see `docs/architecture.md`
§10).

**Advantages.** Simpler and robust to crashes and retries. The retry policy
(backoff, max attempts, stale-lock recovery) is straightforward to reason about.
Duplicate side effects are prevented by idempotency rather than by fragile
delivery guarantees.

**Trade-offs.** Consumers must be carefully written to be idempotent —
notifications need dedupe keys, follow-ups need existence checks, deliveries need
unique keys. The project does this, but it is a real design burden and the
trade-off is that "at least once" is strictly weaker than a promise of "exactly
once".

**At larger scale.** Keep at-least-once and invest in idempotency (e.g. idempotency
keys on every side effect and a distributed dedupe store) rather than chasing
exactly-once delivery.

---

## 6. How workflow idempotency is handled

**Context.** Workflows run in reaction to events, and events can be reprocessed
after a crash/retry. Running a workflow twice for the same event would create
duplicate follow-ups, notifications, and activity records.

**Decision.** Enforce idempotency at three layers: the unique
`(workflow_id, event_id)` constraint on `workflow_executions` plus an existence
check (`get_or_create_execution`) and a `succeeded` short-circuit; per-side-
effect dedupe keys (e.g. notification `dedupe_key`); and existence checks for
follow-ups (same customer + title + scheduled date).

**Advantages.** Duplicate execution is not just unlikely but structurally
prevented, which makes the at-least-once model safe.

**Trade-offs.** Idempotency logic is spread across the workflow engine and the
side-effect services; it must be maintained as new step types are added.

**At larger scale.** Centralize deduplication (idempotency keys) and consider a
distributed store; keep the unique constraints as the backstop.

---

## 7. Why webhook requests use HMAC signatures

**Context.** Webhook receivers need a way to verify that a delivery genuinely
came from FleetParts and was not tampered with in transit.

**Decision.** Sign each delivery with HMAC-SHA256 over `timestamp.body` using a
per-endpoint secret (`backend/app/services/webhooks.py`, `sign_payload`). Headers
`X-FleetParts-Signature`, `X-FleetParts-Timestamp`, and `X-FleetParts-Event-ID`
are sent with every delivery; the timestamp enables freshness/replay checks.

**Advantages.** The secret never travels with the payload, so a leaked payload
does not leak the ability to sign; HMAC is fast and standard; the timestamp lets
a receiver reject stale replays. Secrets are never returned by the API (only a
masked hint) and are never logged.

**Trade-offs.** Secrets must be stored server-side (in the database) and managed;
a symmetric HMAC secret is shared with each receiver, so key rotation matters.

**At larger scale.** Use per-endpoint keys with rotation, add TLS-only delivery
(already required — `https` is allowed and private targets are rejected), and
consider a formal key-management service.

---

## 8. How SSRF protection works

**Context.** Webhooks make outbound HTTP requests to user-supplied URLs. Without
guardrails, a user could point the service at internal addresses (localhost,
private network) to probe or attack internal systems — a Server-Side Request
Forgery (SSRF) vulnerability.

**Decision.** `validate_webhook_url` (`backend/app/services/webhooks.py`) rejects
non-http/https schemes; resolves the hostname; and rejects any resolved address
that is loopback, private, link-local, multicast, reserved, unspecified, CGNAT
(`100.64/10`), or IPv4-mapped. `localhost`/`lvh.me` are rejected without
resolution, redirects are not followed, and a short timeout is enforced.

**Advantages.** This closes the standard SSRF vectors for a demo and makes it
defensible in an interview: you can explain DNS resolution, address classification,
and why redirects are not followed.

**Trade-offs.** It is strict — you cannot deliver to any internal/private host,
so local end-to-end webhook demos require a public endpoint (or the test suite).
This is intentional and documented.

**At larger scale.** Add egress allow-listing, DNS rebinding protection (re-
resolve at request time and pin IPs), and per-tenant network policies.

---

## 9. Why the rate limiter is single-process

**Context.** Login and webhook-management endpoints are abuse-prone and need
throttling.

**Decision.** Use the in-memory `RateLimiter` in `backend/app/core/middleware.py`
(a sliding window keyed by client + path, per minute) on login and webhook ops.

**Advantages.** Zero extra infrastructure; adequate to demonstrate the concept;
easy to test.

**Trade-offs.** The limiter state lives in process memory, so it is not shared
across workers/instances and is reset on restart. For a single-process demo this
is fine; it would not protect a multi-instance deployment.

**At larger scale.** Move rate limiting to a shared store (e.g. Redis) and make
it per-IP and per-account with a sliding-window or token-bucket algorithm.

---

## 10. Why the project is a modular monolith, not microservices

**Context.** Coordinating business workflows (sales → inventory → events →
workflows → notifications/webhooks) requires data consistency and transactional
guarantees. Microservices would add distributed-transaction complexity with no
benefit at this scale.

**Decision.** Build a modular monolith: one FastAPI app with clearly separated
layers (`api/`, `services/`, `models/`, `core/`) and one database. Domain
boundaries are kept clean in code, ready to be split later.

**Advantages.** Atomic transactions across business changes and the outbox are
trivial (same DB); development and testing are fast; the mental model is simple;
the layered structure still provides modularity. The event/outbox layer is the
natural seam that would remain if the system were split.

**Trade-offs.** The whole service scales as one unit; a heavy workload in one
domain affects all others; there is no independent deployability.

**At larger scale.** Extract the event processor (and later the workflow/webhook
engine) into a separate worker service; then, if load requires it, split bounded
contexts into individual services that communicate via the outbox/events contract
already defined here.
