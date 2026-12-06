# Resume Project Entry — FleetParts Operations Demo

Use this as a template for a resume / LinkedIn project section. Every claim is
defensible from the code and the 98-test backend suite. It does **not** claim
production deployment, real customers, or invented metrics.

## Title

**FleetParts Operations Demo — Full-Stack Business Application with Event-Driven Automation**

## Description (2–3 lines)

An end-to-end spare-parts management application (React + FastAPI + SQLite) that
models real business workflows: sales orders, procurement, inventory, and
follow-ups. It implements a transactional outbox, an idempotent workflow engine,
and HMAC-signed, SSRF-protected webhooks.

## Bullets

- Built a layered backend (FastAPI + SQLAlchemy + Pydantic) and a React/TypeScript
  frontend covering CRM, inventory, sales and procurement lifecycles with
  paginated, searchable UIs; **98 backend tests passing**, frontend type-check
  and production build clean.
- Designed a **transactional outbox** that publishes events in the same DB
  transaction as business changes, drained by a background processor with
  bounded batches, backoff/retry, and stale-lock recovery — giving
  **at-least-once** delivery with idempotent consumers (unique execution rows,
  dedupe keys, delivery constraints).
- Implemented a declarative, validated **workflow engine** (follow-ups,
  notifications, activity) and **secure webhooks**: HMAC-SHA256 signatures over
  timestamp+body, masked secrets, and SSRF safeguards that reject non-public
  destinations.
- Versioned the schema with **Alembic migrations** (tested against a throwaway
  DB) and hardened the app with structured JSON logging, security headers, body
  limits, rate limiting, and production-mode config validation.

## Technology stack (one line)

Python · FastAPI · SQLAlchemy · SQLite · Pydantic · pytest · Alembic · React ·
TypeScript · Vite · Tailwind CSS · Axios

---

### Notes for honesty

- Say "demo" / "fictional data", not "production".
- Don't add metrics like "reduced processing time by X%" — none exist.
- The project is a portfolio demonstration, not a delivered commercial system.
