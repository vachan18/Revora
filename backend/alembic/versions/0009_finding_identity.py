"""0009_finding_identity

Adds PR-scoped finding identities so findings keep a stable identity across pushes,
links review findings to them, and records incremental re-review scope and
new/recurring/resolved/reopened counts on reviews (Issue #115).

All new columns are nullable or have server defaults, so existing rows remain valid.
Identities are not backfilled: legacy pull requests bootstrap them on their next push.

Revision ID: 0009_finding_identity
Revises: 0008_digest_last_sent_at
Create Date: 2026-11-21 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_finding_identity"
down_revision: Union[str, None] = "0008_digest_last_sent_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "finding_identities",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "pull_request_id",
            sa.String(length=36),
            sa.ForeignKey("pull_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            sa.String(length=36),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("anchor_hash", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=50), nullable=False, server_default="medium"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("first_seen_review_id", sa.String(length=36), sa.ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True),
        sa.Column("first_seen_commit_sha", sa.String(length=64), nullable=True),
        sa.Column("last_seen_review_id", sa.String(length=36), sa.ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True),
        sa.Column("last_seen_commit_sha", sa.String(length=64), nullable=True),
        sa.Column("resolved_review_id", sa.String(length=36), sa.ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True),
        sa.Column("resolved_commit_sha", sa.String(length=64), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reopened_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("github_comment_id", sa.BigInteger(), nullable=True),
        sa.Column("github_thread_node_id", sa.String(length=100), nullable=True),
        sa.Column("github_resolution_state", sa.String(length=16), nullable=False, server_default="none"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("pull_request_id", "fingerprint", name="uq_finding_identities_pr_fingerprint"),
    )
    op.create_index("ix_finding_identities_pull_request_id", "finding_identities", ["pull_request_id"])
    op.create_index("ix_finding_identities_repository_id", "finding_identities", ["repository_id"])
    op.create_index("ix_finding_identities_pr_status", "finding_identities", ["pull_request_id", "status"])

    with op.batch_alter_table("review_findings") as batch_op:
        batch_op.add_column(sa.Column("fingerprint", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("anchor_hash", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("identity_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("occurrence_state", sa.String(length=16), nullable=True))
        batch_op.create_foreign_key(
            "fk_review_findings_identity_id", "finding_identities", ["identity_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_index("ix_review_findings_identity_id", ["identity_id"])

    with op.batch_alter_table("reviews") as batch_op:
        batch_op.add_column(sa.Column("review_scope", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("base_review_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("base_commit_sha", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("new_findings_count", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("recurring_findings_count", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("resolved_findings_count", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("reopened_findings_count", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("reconciliation_snapshot", sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            "fk_reviews_base_review_id", "reviews", ["base_review_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("reviews") as batch_op:
        batch_op.drop_constraint("fk_reviews_base_review_id", type_="foreignkey")
        for col in (
            "reconciliation_snapshot",
            "reconciled_at",
            "reopened_findings_count",
            "resolved_findings_count",
            "recurring_findings_count",
            "new_findings_count",
            "base_commit_sha",
            "base_review_id",
            "review_scope",
        ):
            batch_op.drop_column(col)

    with op.batch_alter_table("review_findings") as batch_op:
        batch_op.drop_index("ix_review_findings_identity_id")
        batch_op.drop_constraint("fk_review_findings_identity_id", type_="foreignkey")
        for col in ("occurrence_state", "identity_id", "anchor_hash", "fingerprint"):
            batch_op.drop_column(col)

    op.drop_index("ix_finding_identities_pr_status", table_name="finding_identities")
    op.drop_index("ix_finding_identities_repository_id", table_name="finding_identities")
    op.drop_index("ix_finding_identities_pull_request_id", table_name="finding_identities")
    op.drop_table("finding_identities")
