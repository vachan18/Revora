"""0007_durable_review_jobs

Adds persisted job lease/retry/dead-letter state, a GitHub publication ledger,
and a unique (pull_request_id, commit_sha) constraint on reviews.

Revision ID: 0007_durable_review_jobs
Revises: 0006_notification_foundation
Create Date: 2026-11-20 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_durable_review_jobs"
down_revision: Union[str, None] = "0006_notification_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _dedupe_reviews() -> None:
    """Collapse duplicate (pull_request_id, commit_sha) reviews into the newest one.

    Jobs and findings of the removed duplicates are re-pointed at the kept review
    so no history is cascade-deleted by the new unique constraint.
    """
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, pull_request_id, commit_sha FROM reviews "
            "ORDER BY created_at DESC, id DESC"
        )
    ).fetchall()
    keepers: dict[tuple[str, str], str] = {}
    for review_id, pr_id, sha in rows:
        key = (pr_id, sha)
        if key not in keepers:
            keepers[key] = review_id
            continue
        keeper = keepers[key]
        params = {"keeper": keeper, "dup": review_id}
        bind.execute(sa.text("UPDATE review_jobs SET review_id = :keeper WHERE review_id = :dup"), params)
        bind.execute(sa.text("UPDATE review_findings SET review_id = :keeper WHERE review_id = :dup"), params)
        bind.execute(sa.text("DELETE FROM reviews WHERE id = :dup"), {"dup": review_id})


def upgrade() -> None:
    with op.batch_alter_table("review_jobs") as batch_op:
        batch_op.add_column(sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"))
        batch_op.add_column(sa.Column("error_code", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("queued_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("locked_by", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("dead_lettered_at", sa.DateTime(timezone=True), nullable=True))

    _dedupe_reviews()
    with op.batch_alter_table("reviews") as batch_op:
        batch_op.create_unique_constraint("uq_reviews_pr_commit", ["pull_request_id", "commit_sha"])

    op.create_table(
        "review_publications",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("review_id", sa.String(length=36), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("external_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("review_id", "kind", name="uq_review_publications_review_kind"),
    )
    op.create_index("ix_review_publications_review_id", "review_publications", ["review_id"])


def downgrade() -> None:
    op.drop_index("ix_review_publications_review_id", table_name="review_publications")
    op.drop_table("review_publications")

    with op.batch_alter_table("reviews") as batch_op:
        batch_op.drop_constraint("uq_reviews_pr_commit", type_="unique")

    with op.batch_alter_table("review_jobs") as batch_op:
        for column in (
            "dead_lettered_at",
            "next_retry_at",
            "heartbeat_at",
            "lease_expires_at",
            "locked_by",
            "queued_at",
            "error_code",
            "max_attempts",
        ):
            batch_op.drop_column(column)
