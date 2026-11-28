"""0012_reconcile_schema_drift

Reconcile the migrated schema with the SQLAlchemy models (Issue #201).

Earlier features changed models without a matching migration, and tests build their schema
with ``metadata.create_all``, so the gap went unnoticed. A database built with
``alembic upgrade head`` was missing:

* the ``organization_invitations`` table and its indexes;
* ``webhook_deliveries.error_message`` and ``ix_webhook_deliveries_created_delivery``;
* the policy columns on ``review_configurations`` (``organization_id``, ``version``,
  ``max_diff_size_kb``, ``auto_suggest_fixes``, ``generate_unit_tests``, ``overrides``,
  ``last_updated_by_user_id``), and ``repository_id`` must be nullable for org-level configs;
* ``ai_providers.encrypted_api_key`` at the model's width (500 -> 1000);
* ``review_findings`` status index under the model's name (``ix_review_findings_finding_status``).

Uniqueness was also shaped differently: migrations created a UNIQUE constraint plus a separate
plain index, while the models declare a single unique index. Every such column was already
unique, so swapping the shape cannot fail on existing data.

Every step checks what already exists first. That makes this revision safe on a database
built by ``create_all`` and later stamped, and safe if a step was already applied by hand.

Downgrade restores the 0011 shape. It refuses to run while org-level review configurations
(``repository_id IS NULL``) exist, because restoring NOT NULL would require deleting them.

Revision ID: 0012_reconcile_schema_drift
Revises: 0011_review_job_lease_recovery
Create Date: 2026-11-28 18:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0012_reconcile_schema_drift"
down_revision: Union[str, None] = "0011_review_job_lease_recovery"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Columns that must be unique, as (table, column, unique index name declared by the model).
UNIQUE_INDEXES: tuple[tuple[str, str, str], ...] = (
    ("organizations", "slug", "ix_organizations_slug"),
    ("users", "email", "ix_users_email"),
    ("github_installations", "installation_id", "ix_github_installations_installation_id"),
    ("repositories", "github_repo_id", "ix_repositories_github_repo_id"),
    ("repositories", "full_name", "ix_repositories_full_name"),
    ("pull_requests", "github_pr_id", "ix_pull_requests_github_pr_id"),
    ("webhook_deliveries", "delivery_id", "ix_webhook_deliveries_delivery_id"),
    ("review_jobs", "celery_task_id", "ix_review_jobs_celery_task_id"),
    ("notification_preferences", "user_id", "ix_notification_preferences_user_id"),
    ("review_configurations", "repository_id", "ix_review_configurations_repository_id"),
)

# Indexes that existed as plain (non-unique) indexes before this revision; downgrade recreates them.
PLAIN_INDEXES_BEFORE = {name for _, _, name in UNIQUE_INDEXES} - {"ix_pull_requests_github_pr_id"}

# The unique constraint that 0006 created by name; the rest were unnamed column-level constraints.
NAMED_CONSTRAINTS_BEFORE = {("notification_preferences", "user_id"): "uq_notification_preferences_user_id"}

INVITATION_INDEXES: tuple[tuple[str, list[str], bool], ...] = (
    ("ix_organization_invitations_organization_id", ["organization_id"], False),
    ("ix_organization_invitations_email", ["email"], False),
    ("ix_organization_invitations_token", ["token"], True),
    ("ix_org_invitations_org_email", ["organization_id", "email"], False),
    ("ix_org_invitations_status", ["status"], False),
)

REVIEW_CONFIG_FKS = {
    "organization_id": ("fk_review_configurations_organization_id", "organizations", "CASCADE"),
    "last_updated_by_user_id": ("fk_review_configurations_last_updated_by_user_id", "users", "SET NULL"),
}


# --------------------------------------------------------------------------------------------
# Inspection helpers (always re-inspect: each batch operation can rebuild a table on SQLite)
# --------------------------------------------------------------------------------------------


def _inspector() -> sa.Inspector:
    return sa.inspect(op.get_bind())


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _has_table(table: str) -> bool:
    return _inspector().has_table(table)


def _columns(table: str) -> dict[str, dict]:
    return {col["name"]: dict(col) for col in _inspector().get_columns(table)}


def _indexes(table: str) -> dict[str, bool]:
    """Map index name -> unique flag, for indexes that are not backing a constraint."""
    return {
        idx["name"]: bool(idx["unique"])
        for idx in _inspector().get_indexes(table)
        if idx["name"] and not idx.get("duplicates_constraint")
    }


def _unique_constraints_on(table: str, column: str) -> list[str | None]:
    return [uc["name"] for uc in _inspector().get_unique_constraints(table) if uc["column_names"] == [column]]


def _fk_names_on(table: str, column: str) -> list[str | None]:
    return [fk["name"] for fk in _inspector().get_foreign_keys(table) if fk["constrained_columns"] == [column]]


def _sqlite_uq_name(table: str, column: str) -> str:
    return f"uq_{table}_{column}"


def _batch(table: str):
    # On SQLite, give reflected unnamed unique constraints a name so they can be dropped.
    return op.batch_alter_table(table, naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"})


# --------------------------------------------------------------------------------------------
# Upgrade
# --------------------------------------------------------------------------------------------


def _create_organization_invitations() -> None:
    if not _has_table("organization_invitations"):
        op.create_table(
            "organization_invitations",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "organization_id",
                sa.String(length=36),
                sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=50), nullable=False, server_default="member"),
            sa.Column(
                "invited_by_user_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("token", sa.String(length=128), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    existing = _indexes("organization_invitations")
    for name, columns, unique in INVITATION_INDEXES:
        if name not in existing:
            op.create_index(name, "organization_invitations", columns, unique=unique)


def _reconcile_webhook_deliveries() -> None:
    if "error_message" not in _columns("webhook_deliveries"):
        with op.batch_alter_table("webhook_deliveries") as batch:
            batch.add_column(sa.Column("error_message", sa.Text(), nullable=True))
    if "ix_webhook_deliveries_created_delivery" not in _indexes("webhook_deliveries"):
        op.create_index(
            "ix_webhook_deliveries_created_delivery", "webhook_deliveries", ["created_at", "delivery_id"]
        )


def _reconcile_review_configurations() -> None:
    columns = _columns("review_configurations")
    new_columns = [
        sa.Column("organization_id", sa.String(length=36), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("max_diff_size_kb", sa.Integer(), nullable=False, server_default="500"),
        sa.Column("auto_suggest_fixes", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("generate_unit_tests", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("overrides", sa.Text(), nullable=True),
        sa.Column("last_updated_by_user_id", sa.String(length=36), nullable=True),
    ]
    missing = [col for col in new_columns if col.name not in columns]
    needs_nullable = not columns["repository_id"]["nullable"]

    if missing or needs_nullable:
        with op.batch_alter_table("review_configurations") as batch:
            for col in missing:
                batch.add_column(col)
                if col.name in REVIEW_CONFIG_FKS:
                    fk_name, target, ondelete = REVIEW_CONFIG_FKS[col.name]
                    batch.create_foreign_key(fk_name, target, [col.name], ["id"], ondelete=ondelete)
            if needs_nullable:
                batch.alter_column("repository_id", existing_type=sa.String(length=36), nullable=True)

    if "ix_review_configurations_organization_id" not in _indexes("review_configurations"):
        op.create_index(
            "ix_review_configurations_organization_id", "review_configurations", ["organization_id"]
        )


def _widen_encrypted_api_key() -> None:
    current = _columns("ai_providers")["encrypted_api_key"]["type"]
    if getattr(current, "length", None) is not None and current.length < 1000:
        with op.batch_alter_table("ai_providers") as batch:
            batch.alter_column(
                "encrypted_api_key",
                existing_type=sa.String(length=current.length),
                type_=sa.String(length=1000),
                existing_nullable=True,
            )


def _rename_finding_status_index() -> None:
    existing = _indexes("review_findings")
    if "ix_review_findings_status" in existing:
        op.drop_index("ix_review_findings_status", table_name="review_findings")
    if "ix_review_findings_finding_status" not in existing:
        op.create_index("ix_review_findings_finding_status", "review_findings", ["finding_status"])


def _convert_to_unique_index(table: str, column: str, index_name: str) -> None:
    """Replace a UNIQUE constraint (+ plain index) with the model's single unique index."""
    constraints = _unique_constraints_on(table, column)
    index_unique = _indexes(table).get(index_name)
    if index_unique and not constraints:
        return  # already in the model's shape

    with _batch(table) as batch:
        if index_unique is not None:
            batch.drop_index(index_name)
        for name in constraints:
            batch.drop_constraint(name or _sqlite_uq_name(table, column), type_="unique")
        batch.create_index(index_name, [column], unique=True)


def upgrade() -> None:
    _create_organization_invitations()
    _reconcile_webhook_deliveries()
    _reconcile_review_configurations()
    _widen_encrypted_api_key()
    _rename_finding_status_index()
    for table, column, index_name in UNIQUE_INDEXES:
        _convert_to_unique_index(table, column, index_name)


# --------------------------------------------------------------------------------------------
# Downgrade
# --------------------------------------------------------------------------------------------


def _restore_unique_constraint(table: str, column: str, index_name: str) -> None:
    indexes = _indexes(table)
    if _unique_constraints_on(table, column):
        return
    named = NAMED_CONSTRAINTS_BEFORE.get((table, column))
    # Postgres auto-names column-level UNIQUE constraints <table>_<column>_key; reuse that name.
    constraint_name = named or (_sqlite_uq_name(table, column) if _is_sqlite() else f"{table}_{column}_key")
    with _batch(table) as batch:
        if index_name in indexes:
            batch.drop_index(index_name)
        batch.create_unique_constraint(constraint_name, [column])
        if index_name in PLAIN_INDEXES_BEFORE:
            batch.create_index(index_name, [column], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    org_level = bind.execute(
        sa.text("SELECT COUNT(*) FROM review_configurations WHERE repository_id IS NULL")
    ).scalar_one()
    if org_level:
        raise RuntimeError(
            f"Cannot downgrade 0012: {org_level} organization-level review configuration(s) have no "
            "repository_id. Remove or reassign them first; restoring NOT NULL would otherwise lose them."
        )

    for table, column, index_name in reversed(UNIQUE_INDEXES):
        _restore_unique_constraint(table, column, index_name)

    existing = _indexes("review_findings")
    if "ix_review_findings_finding_status" in existing:
        op.drop_index("ix_review_findings_finding_status", table_name="review_findings")
    if "ix_review_findings_status" not in existing:
        op.create_index("ix_review_findings_status", "review_findings", ["finding_status"])

    current = _columns("ai_providers")["encrypted_api_key"]["type"]
    if getattr(current, "length", None) != 500:
        with op.batch_alter_table("ai_providers") as batch:
            batch.alter_column(
                "encrypted_api_key",
                existing_type=sa.String(length=1000),
                type_=sa.String(length=500),
                existing_nullable=True,
            )

    if "ix_review_configurations_organization_id" in _indexes("review_configurations"):
        op.drop_index("ix_review_configurations_organization_id", table_name="review_configurations")
    columns = _columns("review_configurations")
    with op.batch_alter_table("review_configurations") as batch:
        for column in REVIEW_CONFIG_FKS:
            for fk_name in _fk_names_on("review_configurations", column):
                if fk_name:
                    batch.drop_constraint(fk_name, type_="foreignkey")
        for column in (
            "last_updated_by_user_id",
            "overrides",
            "generate_unit_tests",
            "auto_suggest_fixes",
            "max_diff_size_kb",
            "version",
            "organization_id",
        ):
            if column in columns:
                batch.drop_column(column)
        batch.alter_column("repository_id", existing_type=sa.String(length=36), nullable=False)

    if "ix_webhook_deliveries_created_delivery" in _indexes("webhook_deliveries"):
        op.drop_index("ix_webhook_deliveries_created_delivery", table_name="webhook_deliveries")
    if "error_message" in _columns("webhook_deliveries"):
        with op.batch_alter_table("webhook_deliveries") as batch:
            batch.drop_column("error_message")

    if _has_table("organization_invitations"):
        op.drop_table("organization_invitations")
