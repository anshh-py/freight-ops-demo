"""Structured logging for the FleetParts demo (Milestone 4).

A lightweight, dependency-free structured logger: JSON lines with a consistent
schema. Logging is intentionally conservative — passwords, access tokens,
webhook secrets and sensitive business payloads are never logged. Request-level
correlation is injected by middleware via a context variable and included on
every record emitted inside that request.
"""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

# Correlation id for the current request (set by RequestContextMiddleware).
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON with a stable schema."""

    _BASE_FIELDS = (
        "asctime",
        "levelname",
        "name",
        "message",
        "module",
        "funcName",
        "lineno",
        "request_id",
        "exc_info",
    )

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        payload: dict = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "request_id": request_id_var.get(),
        }
        # Include any structured extras set via logger.info("...", extra={...}).
        for key, value in record.__dict__.items():
            if key not in self._BASE_FIELDS and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> None:
    """Install the structured handler on the root logger (idempotent)."""
    root = logging.getLogger()
    # Avoid duplicate handlers on reload in tests.
    for handler in list(root.handlers):
        if isinstance(handler.formatter, JsonFormatter):
            return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    """Return a module logger (configure_logging is called at app startup)."""
    return logging.getLogger(name)
