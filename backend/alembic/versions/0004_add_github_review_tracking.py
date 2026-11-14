"""0004_add_github_review_tracking

Revision ID: 0004_github_review_tracking
Revises: 0003_security_fields
Create Date: 2026-11-14 14:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0004_github_review_tracking'
down_revision: Union[str, None] = '0003_security_fields'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('reviews') as batch_op:
        batch_op.add_column(sa.Column('github_review_id', sa.BigInteger(), nullable=True))
        batch_op.create_index('ix_reviews_github_review_id', ['github_review_id'])

    with op.batch_alter_table('review_findings') as batch_op:
        batch_op.add_column(sa.Column('github_comment_id', sa.BigInteger(), nullable=True))
        batch_op.create_index('ix_review_findings_github_comment_id', ['github_comment_id'])

    with op.batch_alter_table('review_configurations') as batch_op:
        batch_op.add_column(sa.Column('publish_comments_enabled', sa.Boolean(), nullable=False, server_default='1'))


def downgrade() -> None:
    with op.batch_alter_table('review_configurations') as batch_op:
        batch_op.drop_column('publish_comments_enabled')

    with op.batch_alter_table('review_findings') as batch_op:
        batch_op.drop_index('ix_review_findings_github_comment_id')
        batch_op.drop_column('github_comment_id')

    with op.batch_alter_table('reviews') as batch_op:
        batch_op.drop_index('ix_reviews_github_review_id')
        batch_op.drop_column('github_review_id')
