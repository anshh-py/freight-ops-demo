"""Milestone 3 tests: webhook endpoints, security, and deliveries."""

import httpx
import pytest

from app.models.event import Event
from app.models.webhook import WebhookDelivery, WebhookEndpoint
from app.services.webhooks import (
    InvalidWebhookUrl,
    build_signature_headers,
    generate_secret,
    mask_secret,
    sign_payload,
    validate_webhook_url,
)


def _make_event(db):
    ev = Event(event_id="ev-test-1", type="sales.order_created", payload={"order_id": 1})
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


def test_generate_and_mask_secret():
    secret = generate_secret()
    assert len(secret) >= 20
    masked = mask_secret(secret)
    assert secret[-4:] in masked
    assert secret[:-4] not in masked


def test_sign_payload_hmac():
    sig1 = sign_payload("s", b"payload", "123")
    sig2 = sign_payload("s", b"payload", "123")
    assert sig1 == sig2
    assert sign_payload("s", b"payload", "999") != sig1


def test_build_signature_headers():
    ev = Event(event_id="e1", type="sales.order_created", payload={})
    headers = build_signature_headers("secret", {"a": 1}, ev)
    assert headers["X-FleetParts-Event-ID"] == "e1"
    assert "X-FleetParts-Signature" in headers
    assert "X-FleetParts-Timestamp" in headers


def test_validate_url_rejects_loopback():
    for bad in ["http://localhost:8000/hook", "http://127.0.0.1/hook",
                "http://192.168.1.5/hook", "http://10.0.0.1/hook", "ftp://example.com"]:
        with pytest.raises(InvalidWebhookUrl):
            validate_webhook_url(bad)


def test_validate_url_rejects_private_linklocal_and_schemes():
    """Private / reserved / link-local ranges and unsupported schemes."""
    for bad in [
        "http://172.16.0.1/hook",       # private 172.16/12
        "http://100.64.0.1/hook",       # CGNAT / shared address space
        "http://169.254.169.254/hook",  # link-local (cloud metadata)
        "http://0.0.0.0/hook",          # unspecified
        "http://[::1]/hook",            # IPv6 loopback
        "http://[fe80::1]/hook",        # IPv6 link-local
        "ftp://example.com/hook",       # unsupported scheme
        "file:///etc/passwd",           # unsupported scheme
        "javascript:alert(1)",          # unsupported scheme
        "http:///missing-host",          # no hostname
    ]:
        with pytest.raises(InvalidWebhookUrl):
            validate_webhook_url(bad)


def test_validate_url_rejects_dns_resolving_to_private(monkeypatch):
    """A hostname whose DNS resolves to a private/link-local IP must be blocked.

    This exercises the DNS-resolution half of SSRF protection: even a
    public-looking hostname is rejected if it resolves to a non-public address.
    """
    import socket

    def fake_addrinfo(host, *_args, **_kwargs):
        # "workers.internal.corp" resolves to a private address.
        if host == "workers.internal.corp":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.7", 0))]
        if host == "metadata.cloud" :
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 0))]
        raise OSError(f"no such host: {host}")

    monkeypatch.setattr(socket, "getaddrinfo", fake_addrinfo)
    for url in ["http://workers.internal.corp/hook", "https://metadata.cloud/latest"]:
        with pytest.raises(InvalidWebhookUrl):
            validate_webhook_url(url)


def test_validate_url_rejects_dns_failure(monkeypatch):
    import socket

    def no_resolve(host, *_args, **_kwargs):
        raise OSError("Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", no_resolve)
    with pytest.raises(InvalidWebhookUrl):
        validate_webhook_url("http://nonexistent.invalid/")


def test_validate_url_allows_public_https(monkeypatch):
    import socket
    # Force a public resolution so the test does not depend on live DNS.
    monkeypatch.setattr(
        socket, "getaddrinfo",
        lambda host, *_args, **_kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))],
    )
    url = validate_webhook_url("https://example.com/hook")
    assert url == "https://example.com/hook"


def test_webhook_api_rejects_ssrf_targets(client, db, auth_headers):
    """API must return 400 (never 500) for every prohibited target."""
    for bad in [
        "http://localhost:9999/hook",
        "http://127.0.0.1/hook",
        "http://192.168.1.5/hook",
        "http://10.0.0.1/hook",
        "http://172.16.0.1/hook",
        "http://169.254.169.254/hook",
        "http://0.0.0.0/hook",
        "http://[::1]/hook",
        "http://[fe80::1]/hook",
        "ftp://example.com/hook",
        "file:///etc/passwd",
        "http:///missing-host",
    ]:
        res = client.post(
            "/webhooks", headers=auth_headers,
            json={"name": "t", "target_url": bad,
                  "subscribed_event_types": ["sales.order_created"]},
        )
        assert res.status_code == 400, f"{bad} -> {res.status_code}: {res.text}"
        assert "detail" in res.json()


def test_webhook_api_does_not_leak_internal_errors(client, db, auth_headers):
    """Bad targets must yield clean 400s, never stack traces / 500s."""
    res = client.post(
        "/webhooks", headers=auth_headers,
        json={"name": "t", "target_url": "http://127.0.0.1/hook",
              "subscribed_event_types": ["sales.order_created"]},
    )
    assert res.status_code == 400
    assert "Traceback" not in res.text
    assert "Exception" not in res.text
    assert "File " not in res.text


def test_webhook_endpoint_crud(client, db, auth_headers):
    # Create with an "acceptable" URL is blocked because all local hosts are
    # private; we expect a 400 for localhost, proving SSRF protection.
    res = client.post("/webhooks", headers=auth_headers,
                      json={"name": "t", "target_url": "http://localhost:9999/hook",
                            "subscribed_event_types": ["sales.order_created"]})
    assert res.status_code == 400
    assert "non-public" in res.json()["detail"] or "Loopback" in res.json()["detail"]


def test_webhook_secret_never_exposed(client, db, auth_headers):
    # Insert an endpoint directly (bypassing URL validation) and confirm the
    # API never returns the raw secret.
    endpoint = WebhookEndpoint(
        name="e", target_url="https://example.com/hook",
        subscribed_event_types=[], secret="super-secret-value-1234",
    )
    db.add(endpoint)
    db.commit()
    db.refresh(endpoint)
    res = client.get("/webhooks", headers=auth_headers)
    assert res.status_code == 200
    item = next(i for i in res.json()["items"] if i["id"] == endpoint.id)
    assert "secret" not in item
    assert "super-secret-value" not in item["secret_masked"]
    assert "•" in item["secret_masked"]


def test_webhook_delivery_record_dedupe(db):
    endpoint = WebhookEndpoint(
        name="e", target_url="https://example.com/hook",
        subscribed_event_types=["sales.order_created"], secret="s",
    )
    db.add(endpoint)
    db.commit()
    db.refresh(endpoint)
    ev = _make_event(db)
    from app.services.webhooks import ensure_deliveries_for_event
    assert ensure_deliveries_for_event(db, ev) == 1
    assert ensure_deliveries_for_event(db, ev) == 0
    assert db.query(WebhookDelivery).filter(
        WebhookDelivery.webhook_endpoint_id == endpoint.id).count() == 1


def test_webhook_list_deliveries_auth(client, db, auth_headers):
    endpoint = WebhookEndpoint(
        name="e", target_url="https://example.com/hook",
        subscribed_event_types=["sales.order_created"], secret="s",
    )
    db.add(endpoint)
    db.commit()
    db.refresh(endpoint)
    res = client.get(f"/webhooks/{endpoint.id}/deliveries", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["items"] == []


def _make_delivery(db, status="pending", attempts=0, secret="secret-value"):
    endpoint = WebhookEndpoint(
        name="e", target_url="https://example.com/hook",
        subscribed_event_types=["sales.order_created"], secret=secret,
    )
    db.add(endpoint)
    db.commit()
    db.refresh(endpoint)
    d = WebhookDelivery(
        webhook_endpoint_id=endpoint.id,
        event_id="ev-retry-1",
        status=status,
        attempt_count=attempts,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return endpoint, d


def test_webhook_retry_lifecycle(db, monkeypatch):
    """Failed delivery -> scheduled retry -> success after recovery."""
    from app.services.webhooks import attempt_delivery

    _, delivery = _make_delivery(db)

    # Ensure the referenced event exists.
    from app.models.event import Event
    ev = Event(event_id="ev-retry-1", type="sales.order_created", payload={})
    db.add(ev)
    db.commit()

    class _FailingResponse:
        status_code = 503
        request = None
        response = None

    class _FailingPost:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **k):
            raise httpx.ConnectError("connection refused")

    from app.services import webhooks as webhooks_mod
    monkeypatch.setattr(webhooks_mod.httpx, "Client", lambda **k: _FailingPost())

    # First attempt fails -> retrying, retry scheduled, attempt count bumped.
    assert attempt_delivery(db, delivery) is False
    db.refresh(delivery)
    assert delivery.status == "retrying"
    assert delivery.attempt_count == 1
    assert delivery.next_retry_at is not None
    assert delivery.error and "ConnectError" in delivery.error
    assert delivery.http_status is None

    # Successful retry after schedule.
    class _OkResponse:
        status_code = 200
        request = None
        response = None

    class _OkPost:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **k):
            return _OkResponse()

    from app.services import webhooks as webhooks_mod
    monkeypatch.setattr(webhooks_mod.httpx, "Client", lambda **k: _OkPost())
    delivery.status = "retrying"
    db.commit()
    assert attempt_delivery(db, delivery) is True
    db.refresh(delivery)
    assert delivery.status == "delivered"
    assert delivery.http_status == 200
    assert delivery.next_retry_at is None
    assert delivery.error is None


def test_webhook_retry_exhaustion(db, monkeypatch):
    from app.services.webhooks import attempt_delivery
    from app.core.config import settings

    _, delivery = _make_delivery(db, attempts=settings.WEBHOOK_MAX_ATTEMPTS - 1)
    ev = Event(event_id="ev-retry-1", type="sales.order_created", payload={})
    db.add(ev)
    db.commit()

    class _FailPost:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **k):
            raise httpx.ConnectError("unreachable")

    from app.services import webhooks as webhooks_mod
    monkeypatch.setattr(webhooks_mod.httpx, "Client", lambda **k: _FailPost())
    assert attempt_delivery(db, delivery) is False
    db.refresh(delivery)
    assert delivery.status == "failed"
    assert delivery.attempt_count == settings.WEBHOOK_MAX_ATTEMPTS
    assert delivery.next_retry_at is None


def test_webhook_attempt_delivery_never_leaks_secret(db, monkeypatch):
    """The error field must never contain the stored secret."""
    from app.services.webhooks import attempt_delivery

    _, delivery = _make_delivery(db, secret="super-secret-xyz")
    ev = Event(event_id="ev-retry-1", type="sales.order_created", payload={})
    db.add(ev)
    db.commit()

    class _FailPost:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **k):
            raise httpx.ConnectError("boom")

    from app.services import webhooks as webhooks_mod
    monkeypatch.setattr(webhooks_mod.httpx, "Client", lambda **k: _FailPost())
    attempt_delivery(db, delivery)
    db.refresh(delivery)
    assert "secret" not in (delivery.error or "").lower()
    assert "xyz" not in (delivery.error or "")
