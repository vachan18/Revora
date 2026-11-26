"""0008_add_digest_last_sent_at

Adds notification_preferences.last_digest_sent_at, the per-user marker that makes
daily digest dispatch idempotent (Issue #181). Nullable, no backfill: NULL means
"never sent", so the first scheduled run after deploy sends normally.

Revision ID: 0008_digest_last_sent_at
Revises: 0007_durable_review_jobs
Create Date: 2026-11-21 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_digest_last_sent_at"
down_revision: Union[str, None] = "0007_durable_review_jobs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("notification_preferences") as batch_op:
        batch_op.add_column(sa.Column("last_digest_sent_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("notification_preferences") as batch_op:
        batch_op.drop_column("last_digest_sent_at")
