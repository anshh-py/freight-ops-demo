"""Milestone 4 — Alembic migration tests.

Verifies that the initial schema migration applies cleanly to a temporary
database and produces the expected tables. Uses the Alembic Python API directly
so no CLI/database-management command is required.
"""

import os
import tempfile

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, inspect, text


def _sqlite_url(db_path: str) -> URL:
    # Build the URL with SQLAlchemy's URL constructor so Windows absolute paths
    # (drive letters / backslashes) are encoded reliably. Return the URL object;
    # rendering it to a string percent-encodes the path, and routing that string
    # through Alembic's ConfigParser would trip over "%" interpolation.
    return URL.create(drivername="sqlite", database=os.path.abspath(db_path))


def _alembic_config(db_path: str) -> Config:
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(os.path.join(backend_dir, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(backend_dir, "migrations"))
    # Attach the URL object directly (instead of writing it into the ini) so the
    # value never goes through ConfigParser interpolation.
    cfg.sqlalchemy_url_object = _sqlite_url(db_path)
    return cfg


def test_initial_migration_applies_to_temp_db():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name
    try:
        cfg = _alembic_config(db_path)
        command.upgrade(cfg, "head")

        engine = create_engine(_sqlite_url(db_path))
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        for expected in (
            "users",
            "customers",
            "products",
            "sales_orders",
            "sales_order_items",
            "activities",
            "suppliers",
            "purchase_orders",
            "purchase_order_items",
            "inventory_movements",
            "follow_ups",
            "events",
            "automation_workflows",
            "workflow_executions",
            "workflow_execution_steps",
            "notifications",
            "webhook_endpoints",
            "webhook_deliveries",
        ):
            assert expected in tables, f"missing table {expected}"
        # The delivery uniqueness constraint must be present.
        uq = [
            c
            for c in inspector.get_unique_constraints("webhook_deliveries")
            if c.get("name") == "uq_delivery_endpoint_event"
        ]
        assert uq

        # Verify representative indexes exist (unique + composite).
        users_indexes = inspector.get_indexes("users")
        assert any(
            ix["name"] == "ix_users_username" and ix["unique"]
            for ix in users_indexes
        )
        products_indexes = inspector.get_indexes("products")
        assert any(
            ix["name"] == "ix_products_sku" and ix["unique"]
            for ix in products_indexes
        )
        events_index_names = {ix["name"] for ix in inspector.get_indexes("events")}
        assert "ix_events_type_created_at" in events_index_names
        engine.dispose()
    finally:
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            pass


def test_migration_preserves_existing_records_on_reapply():
    """Re-running upgrade against an already-migrated database must NOT delete
    or reset representative demo records."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name
    try:
        cfg = _alembic_config(db_path)
        command.upgrade(cfg, "head")

        engine = create_engine(_sqlite_url(db_path))
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (username, full_name, email, hashed_password, is_active) "
                    "VALUES (:u, :f, :e, :h, 1)"
                ),
                {"u": "admin", "f": "FleetParts Admin", "e": "admin@fleetparts.demo",
                 "h": "pbkdf2_sha256$salt$digest"},
            )
        with engine.connect() as conn:
            count_before = conn.execute(text("SELECT COUNT(*) FROM users")).scalar_one()
        assert count_before == 1

        # Re-apply the migration against the populated database.
        command.upgrade(cfg, "head")

        with engine.connect() as conn:
            count_after = conn.execute(text("SELECT COUNT(*) FROM users")).scalar_one()
            username = conn.execute(
                text("SELECT username FROM users WHERE username = 'admin'")
            ).scalar_one()
            revision = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert count_after == 1, "existing records must not be deleted/reset by re-migration"
        assert username == "admin"
        assert revision == "60543a34fc28"
        engine.dispose()
    finally:
        try:
            if os.path.exists(db_path):
                os.remove(db_path)
        except PermissionError:
            pass


def test_initial_migration_is_idempotent_offset_offline_sql():
    """Offline mode should emit valid SQL without connecting to a DB."""
    with tempfile.TemporaryDirectory() as tmp:
        cfg = _alembic_config(os.path.join(tmp, "x.db"))
        # Offline mode writes SQL to stdout; it should not raise.
        command.upgrade(cfg, "head", sql=True)
