"""FleetParts Operations Demo — FastAPI application entrypoint.

This is a fictional demonstration application. It is independent of any
production system and contains no real credentials, customers, suppliers or
business data.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import (
    activity,
    auth,
    customers,
    dashboard,
    events,
    follow_ups,
    inventory,
    inventory_movements,
    notifications,
    products,
    purchase_orders,
    sales,
    suppliers,
    webhooks,
    workflows,
)
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (
    BodyLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.database import Base, engine, get_db
from app.services.event_processor import processor_loop

logger = get_logger(__name__)


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    processor_task: asyncio.Task | None = None
    if settings.PROCESSOR_ENABLED:
        processor_task = asyncio.create_task(processor_loop())
    yield
    if processor_task is not None:
        processor_task.cancel()
        try:
            await processor_task
        except asyncio.CancelledError:
            pass


configure_logging(logging.INFO)

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description=(
        "FleetParts Operations Demo — a fictional commercial spare-parts management "
        "application. Not affiliated with any real business."
    ),
    lifespan=lifespan,
)

# Order matters: the request-context middleware should run first so correlation
# ids are available to everything downstream.
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)

# Allow only configured origins (defaults to the local frontend dev server).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins(),
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Never leak internal details to API clients; log them instead."""
    path = request.scope.get("path", "unknown")
    logger.error("unhandled_error", exc_info=exc, extra={"path": path})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "app": settings.APP_NAME}


@app.get("/health/live", tags=["system"])
def liveness():
    """Liveness: the process is up and able to serve requests."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["system"])
def readiness(db: Annotated[Session, Depends(get_db)]):
    """Readiness: dependencies (here, the database) are reachable."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover
        logger.error("readiness_check_failed", exc_info=True)
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return {"status": "ready", "database": "ok"}


app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(products.router)
app.include_router(inventory.router)
app.include_router(inventory_movements.router)
app.include_router(sales.router)
app.include_router(suppliers.router)
app.include_router(purchase_orders.router)
app.include_router(follow_ups.router)
app.include_router(activity.router)
app.include_router(dashboard.router)
app.include_router(events.router)
app.include_router(workflows.router)
app.include_router(notifications.router)
app.include_router(webhooks.router)
