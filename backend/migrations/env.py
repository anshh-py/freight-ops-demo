"""Alembic migration environment.

Wired to the app's SQLAlchemy models and its configured DATABASE_URL. You can
override the database for a given run with the ``DATABASE_URL`` environment
variable (e.g. to test against a temporary database)::

    DATABASE_URL=sqlite:///./temp.db alembic upgrade head
"""

import os

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import settings
from app.database import Base

# The Alembic ``sqlalchemy.url`` config option takes precedence so that tools
# and tests can target a specific database (e.g. a temporary DB). When it is not
# set, we fall back to the DATABASE_URL environment variable, and finally to the
# application settings.
config = context.config


def _database_url():
    """Return the DB URL for this migration run.

    Precedence:
    1. An explicit :class:`~sqlalchemy.engine.URL` object attached to the
       Alembic config (test and tooling callers set this to avoid ConfigParser
       ``%`` interpolation issues with Windows paths).
    2. The ``sqlalchemy.url`` ini option.
    3. The ``DATABASE_URL`` environment variable.
    4. The application settings default.
    """
    url_object = getattr(config, "sqlalchemy_url_object", None)
    if url_object is not None:
        return url_object
    cfg_url = config.get_main_option("sqlalchemy.url")
    if cfg_url:
        return cfg_url
    return os.environ.get("DATABASE_URL", settings.DATABASE_URL)

# Import all models so they are registered on Base.metadata.
from app.models import (  # noqa: F401
    Activity,
    AutomationWorkflow,
    Customer,
    Event,
    FollowUp,
    InventoryMovement,
    Notification,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    SalesOrderItem,
    Supplier,
    User,
    WebhookDelivery,
    WebhookEndpoint,
    WorkflowExecution,
    WorkflowExecutionStep,
)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL, no DB connection)."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (apply to a live connection)."""
    url = _database_url()
    # ``url`` may be a URL object or a string; normalize before the sqlite check.
    drivername = getattr(url, "drivername", url)
    connectable = create_engine(
        url,
        poolclass=pool.NullPool,
        connect_args={"check_same_thread": False}
        if drivername.startswith("sqlite")
        else {},
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
