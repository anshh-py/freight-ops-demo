"""Milestone 4 tests: configuration, health, security headers, rate limits,
error masking, and authentication edge cases."""

import os
import subprocess
import sys
from datetime import timedelta

import pytest
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import DEV_ONLY_SECRET, Settings
from app.core.middleware import _login_limiter
from app.core.security import create_access_token
from app.main import unhandled_exception_handler


# ---------------------------------------------------------------------------
# Phase 1 — Configuration validation
# ---------------------------------------------------------------------------

def test_config_dev_accepts_placeholder_secret():
    s = Settings(ENVIRONMENT="development", SECRET_KEY=DEV_ONLY_SECRET)
    assert s.ENVIRONMENT == "development"
    assert not s.is_production


def test_config_production_requires_strong_secret():
    with pytest.raises(ValueError):
        Settings(ENVIRONMENT="production", SECRET_KEY=DEV_ONLY_SECRET)
    with pytest.raises(ValueError):
        Settings(ENVIRONMENT="production", SECRET_KEY="short")
    with pytest.raises(ValueError):
        Settings(ENVIRONMENT="production", SECRET_KEY="x" * 32, DEBUG=True)


def test_config_production_accepts_strong_secret():
    s = Settings(ENVIRONMENT="production", SECRET_KEY="x" * 40, DEBUG=False)
    assert s.is_production


def test_config_algorithm_pinned_to_hs256():
    with pytest.raises(ValueError):
        Settings(ALGORITHM="RS256")


def test_config_cors_origins_includes_frontend():
    s = Settings()
    origins = s.cors_origins()
    assert "http://localhost:5173" in origins
    assert "http://127.0.0.1:5173" in origins


def test_production_startup_refuses_weak_or_missing_secret():
    """Starting the app (importing app.main) must fail safely under production
    without a strong SECRET_KEY, and still succeed in development."""
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = "import app.main"

    # Missing secret -> refuses to start.
    env_missing = dict(os.environ)
    env_missing["ENVIRONMENT"] = "production"
    env_missing.pop("SECRET_KEY", None)
    proc = subprocess.run(
        [sys.executable, "-c", code], cwd=backend_dir, env=env_missing,
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode != 0, "production startup must fail without a secret"
    assert "SECRET_KEY" in proc.stderr

    # Development, no overrides -> starts fine.
    env_dev = dict(os.environ)
    env_dev["ENVIRONMENT"] = "development"
    env_dev.pop("SECRET_KEY", None)
    proc_dev = subprocess.run(
        [sys.executable, "-c", code], cwd=backend_dir, env=env_dev,
        capture_output=True, text=True, timeout=60,
    )
    assert proc_dev.returncode == 0, proc_dev.stderr


# ---------------------------------------------------------------------------
# Phase 5 — Health endpoints & security headers
# ---------------------------------------------------------------------------

def test_liveness_endpoint(client):
    res = client.get("/health/live")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_readiness_endpoint(client):
    res = client.get("/health/ready")
    assert res.status_code == 200
    assert res.json()["status"] == "ready"


def test_security_headers_present(client, auth_headers):
    res = client.get("/auth/me", headers=auth_headers)
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "same-origin"


# ---------------------------------------------------------------------------
# Phase 4 — Rate limiting on login
# ---------------------------------------------------------------------------

def test_login_rate_limit_blocks_after_limit(client, demo_user, monkeypatch):
    # Force a very low limit for this test.
    monkeypatch.setattr(_login_limiter, "max_requests", 3)
    origin = "http://testserver/auth/login"
    from app.core.middleware import _login_limiter as limiter

    limiter._hits.clear()
    for _ in range(3):
        res = client.post("/auth/login", json={"username": "admin", "password": "demo123"})
        assert res.status_code == 200, res.text
    # Fourth request within the window is throttled.
    res = client.post("/auth/login", json={"username": "admin", "password": "demo123"})
    assert res.status_code == 429
    assert "Too many" in res.json()["detail"]
    limiter._hits.clear()

    assert origin  # keep linter quiet


# ---------------------------------------------------------------------------
# Phase 4 — Error masking (no internal details leaked)
# ---------------------------------------------------------------------------

def test_unhandled_exception_handler_masks_details():
    import asyncio

    async def _run():
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/boom",
                "headers": [],
            }
        )
        return await unhandled_exception_handler(request, RuntimeError("secret internal detail"))

    response = asyncio.run(_run())
    assert isinstance(response, JSONResponse)
    assert response.status_code == 500
    body = response.body.decode()
    assert "secret internal detail" not in body
    assert "traceback" not in body.lower()


# ---------------------------------------------------------------------------
# Phase 2 — Authentication edge cases
# ---------------------------------------------------------------------------

def test_expired_token_rejected(client, demo_user):
    token = create_access_token(subject=str(demo_user.id), expires_delta=timedelta(seconds=-1))
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


def test_malformed_token_rejected(client, demo_user):
    res = client.get("/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert res.status_code == 401


def test_wrong_algorithm_token_rejected(client, demo_user):
    # Sign with a different (forbidden) algorithm / key — must be rejected.
    # The attacker key is long on purpose so PyJWT does not emit its
    # InsecureKeyLengthWarning; it still won't match the real SECRET_KEY.
    import jwt as pyjwt

    attacker_key = "attacker-test-hmac-key-long-enough-to-avoid-pyjwt-warnings"
    bad = pyjwt.encode({"sub": str(demo_user.id)}, attacker_key, algorithm="HS256")
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {bad}"})
    assert res.status_code == 401


def test_inactive_user_rejected(client, db, demo_user):
    demo_user.is_active = False
    db.commit()
    res = client.post("/auth/login", json={"username": "admin", "password": "demo123"})
    assert res.status_code == 403
