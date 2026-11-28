"""Migrations must build the schema the models declare (Issue #201).

The shared test fixtures build tables with ``metadata.create_all``, so they cannot notice a model
change that has no migration. These tests build the schema with ``alembic upgrade head`` and
compare it to the models, and exercise the corrective revision 0012 on its own.
"""

import sqlite3

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import settings
from app.models import Base
from app.models.organization import Organization
from app.models.review_configuration import ReviewConfiguration
from app.models.webhook_delivery import WebhookDelivery

PRE_RECONCILE = "0011_review_job_lease_recovery"
RECONCILE = "0012_reconcile_schema_drift"


@pytest.fixture
def migrated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "migrated.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    return db_file, Config("alembic.ini")


def _drift(db_file) -> list:
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    try:
        with engine.connect() as conn:
            return compare_metadata(MigrationContext.configure(conn), Base.metadata)
    finally:
        engine.dispose()


def _session(db_file) -> Session:
    return Session(create_engine(f"sqlite:///{db_file.as_posix()}"))


def test_upgrade_head_has_no_model_drift(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, "head")

    diff = _drift(db_file)
    assert diff == [], f"Models and migrations differ; add a migration for: {diff}"


def test_webhook_delivery_with_error_message_persists_on_migrated_db(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, "head")

    with _session(db_file) as session:
        session.add(
            WebhookDelivery(delivery_id="d-1", event_type="pull_request", status="failed", error_message="boom")
        )
        session.commit()
        stored = session.scalars(select(WebhookDelivery)).one()
        assert stored.error_message == "boom"


def test_org_level_review_configuration_persists_on_migrated_db(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, "head")

    with _session(db_file) as session:
        org = Organization(name="Acme", slug="acme")
        session.add(org)
        session.flush()
        session.add(ReviewConfiguration(repository_id=None, organization_id=org.id, overrides='["rules_profile"]'))
        session.commit()
        config = session.scalars(select(ReviewConfiguration)).one()
        assert config.repository_id is None
        assert config.organization_id == org.id
        assert (config.version, config.max_diff_size_kb) == (1, 500)


def test_0012_backfills_policy_defaults_on_existing_review_configurations(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, PRE_RECONCILE)
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO review_configurations (id, repository_id, created_at, updated_at) "
            "VALUES ('cfg-1', 'repo-1', '2026-11-01 00:00:00', '2026-11-01 00:00:00')"
        )

    command.upgrade(cfg, "head")

    with sqlite3.connect(db_file) as conn:
        row = conn.execute(
            "SELECT repository_id, version, max_diff_size_kb, auto_suggest_fixes, generate_unit_tests, "
            "organization_id FROM review_configurations WHERE id = 'cfg-1'"
        ).fetchone()
    assert row == ("repo-1", 1, 500, 1, 1, None)


def test_uniqueness_still_enforced_after_0012(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, "head")

    insert_user = (
        "INSERT INTO users (id, email, hashed_password, role, is_active, is_superuser, created_at, updated_at) "
        "VALUES (?, 'dup@example.com', 'x', 'member', 1, 0, '2026-11-01', '2026-11-01')"
    )
    with sqlite3.connect(db_file) as conn:
        conn.execute(insert_user, ("u-1",))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(insert_user, ("u-2",))

    with _session(db_file) as session:
        session.add_all([WebhookDelivery(delivery_id="same", event_type="ping"), WebhookDelivery(delivery_id="same", event_type="ping")])
        with pytest.raises(IntegrityError):
            session.commit()


def test_0012_is_a_no_op_on_a_create_all_schema(migrated_db):
    """A database built by create_all and stamped must upgrade cleanly and stay drift-free.

    create_all builds today's models, which already include columns added by revisions after 0012,
    so the upgrade stops at 0012: the revision under test.
    """
    db_file, cfg = migrated_db
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(engine)
    engine.dispose()
    command.stamp(cfg, PRE_RECONCILE)

    command.upgrade(cfg, RECONCILE)

    assert _drift(db_file) == []


def test_0012_round_trips(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, "head")
    command.downgrade(cfg, PRE_RECONCILE)

    with sqlite3.connect(db_file) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        webhook_columns = {row[1] for row in conn.execute("PRAGMA table_info(webhook_deliveries)")}
    assert "organization_invitations" not in tables
    assert "error_message" not in webhook_columns

    command.upgrade(cfg, "head")
    assert _drift(db_file) == []


def test_0012_downgrade_refuses_to_drop_org_level_configurations(migrated_db):
    db_file, cfg = migrated_db
    command.upgrade(cfg, "head")
    with _session(db_file) as session:
        org = Organization(name="Acme", slug="acme")
        session.add(org)
        session.flush()
        session.add(ReviewConfiguration(repository_id=None, organization_id=org.id))
        session.commit()

    with pytest.raises(RuntimeError, match="organization-level review configuration"):
        command.downgrade(cfg, PRE_RECONCILE)
