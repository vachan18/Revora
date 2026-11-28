"""0011_review_job_lease_recovery

Time-to-recovery for review jobs taken back from dead workers (Issue #183):

* review_jobs.last_lease_recovered_at: when the sweeper last reclaimed the job from a dead worker.
* review_jobs.last_lease_recovery_seconds: seconds between the worker's last heartbeat and that recovery.

Purely additive nullable columns, so the previous release keeps working against the upgraded
schema and rollback is a clean drop.

Revision ID: 0011_review_job_lease_recovery
Revises: 0010_ai_observability
Create Date: 2026-11-28 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011_review_job_lease_recovery"
down_revision: Union[str, None] = "0010_ai_observability"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("review_jobs") as batch:
        batch.add_column(sa.Column("last_lease_recovered_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("last_lease_recovery_seconds", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("review_jobs") as batch:
        batch.drop_column("last_lease_recovery_seconds")
        batch.drop_column("last_lease_recovered_at")
