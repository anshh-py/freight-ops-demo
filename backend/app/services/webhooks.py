"""Webhook signing, URL validation (SSRF-safe) and delivery (Milestone 3).

Security posture
----------------
- Only authenticated users can manage endpoints (enforced at the router).
- Target URLs are validated strictly: scheme must be http/https, the hostname
  is resolved and any loopback / private / link-local address is rejected.
  This blocks SSRF and internal-network access.
- Outbound requests use a short timeout.
- Requests are signed with HMAC-SHA256 using a per-endpoint secret stored only
  in the database and never returned through the API.
- Signatures include the event payload, a timestamp header and the event id so
  a receiver can verify freshness (anti-replay) and integrity.
"""

import ipaddress
import hmac
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.event import Event
from app.models.webhook import WebhookDelivery, WebhookEndpoint

# Headers we send with every delivery.
HDR_SIGNATURE = "X-FleetParts-Signature"
HDR_TIMESTAMP = "X-FleetParts-Timestamp"
HDR_EVENT_ID = "X-FleetParts-Event-ID"


# ---------------------------------------------------------------------------
# Secrets
# ---------------------------------------------------------------------------

def generate_secret() -> str:
    """Return a fresh random secret used for signing deliveries."""
    return secrets.token_urlsafe(32)


def mask_secret(secret: str) -> str:
    """Show only the last 4 characters of a secret for display."""
    if not secret:
        return ""
    if len(secret) <= 4:
        return "••••"
    return "••••••••" + secret[-4:]


# ---------------------------------------------------------------------------
# SSRF-safe URL validation
# ---------------------------------------------------------------------------

class InvalidWebhookUrl(ValueError):
    """Raised when a webhook target URL is not safe to use."""


# Shared address space (RFC 6598, 100.64.0.0/10). Python's ipaddress does not
# mark this range private/reserved, but it is not a public destination and is
# used for carrier-grade NAT — it must not be reachable from a webhook.
_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_multicast:
        return True
    if ip.is_reserved or ip.is_unspecified:
        return True
    # IPv4-mapped IPv6 addresses can smuggle an IPv4 target.
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return True
        # Re-parse mapped/embedded IPv4 so CGNAT also applies to IPv6 literals
        # carrying an IPv4 target (e.g. ::ffff:100.64.0.1).
        return False
    if ip in _CGNAT_NETWORK:
        return True
    return False


def validate_webhook_url(url: str) -> str:
    """Validate a webhook target URL. Returns the normalized URL.

    Rejects unsupported schemes, empty hosts, and any host that resolves to a
    loopback, private, link-local or otherwise non-public address. This is the
    core SSRF protection — do not weaken it for local testing.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise InvalidWebhookUrl("Only http/https webhook URLs are supported")
    host = parsed.hostname
    if not host:
        raise InvalidWebhookUrl("Webhook URL must include a hostname")

    # Directly reject obvious hostnames without resolving them.
    if host.lower() in {"localhost", "lvh.me"}:
        raise InvalidWebhookUrl("Loopback hosts are not allowed")

    # Resolve to ensure the target is a public address.
    import socket

    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as exc:
        raise InvalidWebhookUrl(f"Could not resolve webhook host: {exc}") from exc

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if _is_blocked_ip(ip):
            raise InvalidWebhookUrl("Webhook target resolves to a non-public address")

    return url


# ---------------------------------------------------------------------------
# Signing
# ---------------------------------------------------------------------------

def sign_payload(secret: str, body: bytes, timestamp: str) -> str:
    """HMAC-SHA256 signature over ``timestamp.body``."""
    message = f"{timestamp}.".encode("utf-8") + body
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def build_signature_headers(
    secret: str, payload: dict[str, Any], event: Event
) -> dict[str, str]:
    """Return headers for a signed delivery."""
    body = _json_bytes(payload)
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    signature = sign_payload(secret, body, timestamp)
    return {
        "Content-Type": "application/json",
        HDR_SIGNATURE: signature,
        HDR_TIMESTAMP: timestamp,
        HDR_EVENT_ID: event.event_id,
    }


def _json_bytes(payload: dict[str, Any]) -> bytes:
    import json

    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


# ---------------------------------------------------------------------------
# Delivery records
# ---------------------------------------------------------------------------

def ensure_deliveries_for_event(db: Session, event: Event) -> int:
    """Create (deduplicated) delivery rows for every enabled subscribed endpoint.

    Idempotency: the unique constraint (endpoint, event) prevents duplicate
    delivery records even if this event is processed again after a crash.
    """
    endpoints = (
        db.query(WebhookEndpoint)
        .filter(WebhookEndpoint.enabled.is_(True))
        .all()
    )
    created = 0
    for endpoint in endpoints:
        if event.type not in (endpoint.subscribed_event_types or []):
            continue
        existing = (
            db.query(WebhookDelivery)
            .filter(
                WebhookDelivery.webhook_endpoint_id == endpoint.id,
                WebhookDelivery.event_id == event.event_id,
            )
            .first()
        )
        if existing is not None:
            continue
        db.add(
            WebhookDelivery(
                webhook_endpoint_id=endpoint.id,
                event_id=event.event_id,
                status="pending",
                attempt_count=0,
            )
        )
        created += 1
    if created:
        db.flush()
    return created


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------

def attempt_delivery(db: Session, delivery: WebhookDelivery) -> bool:
    """Perform one HTTP delivery attempt. Returns True on success."""
    endpoint = db.get(WebhookEndpoint, delivery.webhook_endpoint_id)
    if endpoint is None:
        delivery.status = "failed"
        delivery.error = "Endpoint no longer exists"
        db.commit()
        return False

    event = db.query(Event).filter(Event.event_id == delivery.event_id).first()
    if event is None:
        delivery.status = "failed"
        delivery.error = "Referenced event not found"
        db.commit()
        return False

    payload = {
        "event_id": event.event_id,
        "type": event.type,
        "version": event.version,
        "created_at": event.created_at.isoformat() if event.created_at else None,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "payload": event.payload,
    }
    headers = build_signature_headers(endpoint.secret, payload, event)

    delivery.attempt_count += 1
    delivery.last_attempt_at = datetime.now(timezone.utc)

    try:
        # SSRF safety is enforced at creation time; we keep the strict timeout.
        with httpx.Client(timeout=settings.WEBHOOK_TIMEOUT_SECONDS) as client:
            response = client.post(endpoint.target_url, json=payload, headers=headers)
        delivery.http_status = response.status_code
        if 200 <= response.status_code < 300:
            delivery.status = "delivered"
            delivery.next_retry_at = None
            delivery.error = None
            db.commit()
            return True
        raise httpx.HTTPStatusError(
            f"Unexpected status {response.status_code}", request=response.request, response=response
        )
    except Exception as exc:  # noqa: BLE001
        delivery.error = f"{type(exc).__name__}: {exc}"
        if delivery.attempt_count >= settings.WEBHOOK_MAX_ATTEMPTS:
            delivery.status = "failed"
            delivery.next_retry_at = None
        else:
            delivery.status = "retrying"
            delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=5)
        db.commit()
        return False
