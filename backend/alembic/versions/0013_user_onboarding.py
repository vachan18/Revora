"""0013_user_onboarding

Adds per-user onboarding state and a linked GitHub login (Issue #145).

* ``onboarding_completed`` / ``onboarding_step`` drive the post-sign-in redirect into the admin
  setup wizard or the member welcome tour.
* ``github_login`` / ``github_login_verified`` attribute pull requests to a REVORA user. A login
  captured from GitHub OAuth is verified; one typed in by the user is not.

Backfill: every user that exists before this revision is marked ``onboarding_completed = true``,
so people already using REVORA are never pushed into the first-run wizard. Users created after
the upgrade get the server default ``false``.

Revision ID: 0013_user_onboarding
Revises: 0012_reconcile_schema_drift
Create Date: 2026-11-29 09:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0013_user_onboarding"
down_revision: Union[str, None] = "0012_reconcile_schema_drift"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("onboarding_completed", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(sa.Column("onboarding_step", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("github_login", sa.String(length=39), nullable=True))
        batch_op.add_column(
            sa.Column("github_login_verified", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.create_index("ix_users_github_login", ["github_login"], unique=True)

    # Users who predate onboarding have already found their way around; never redirect them.
    op.execute(sa.text("UPDATE users SET onboarding_completed = :done").bindparams(done=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_github_login")
        batch_op.drop_column("github_login_verified")
        batch_op.drop_column("github_login")
        batch_op.drop_column("onboarding_step")
        batch_op.drop_column("onboarding_completed")
