"""0003_add_finding_security_fields

Revision ID: 0003_security_fields
Revises: 0002_webhooks
Create Date: 2026-11-14 09:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0003_security_fields'
down_revision: Union[str, None] = '0002_webhooks'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('review_findings') as batch_op:
        batch_op.add_column(sa.Column('source', sa.String(length=100), nullable=False, server_default='static'))
        batch_op.add_column(sa.Column('rule_id', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('cwe_id', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('owasp_category', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('finding_status', sa.String(length=50), nullable=False, server_default='open'))
        batch_op.add_column(sa.Column('dismissal_reason', sa.Text(), nullable=True))
        batch_op.create_index('ix_review_findings_source', ['source'])
        batch_op.create_index('ix_review_findings_rule_id', ['rule_id'])
        batch_op.create_index('ix_review_findings_cwe_id', ['cwe_id'])
        batch_op.create_index('ix_review_findings_status', ['finding_status'])


def downgrade() -> None:
    with op.batch_alter_table('review_findings') as batch_op:
        batch_op.drop_index('ix_review_findings_status')
        batch_op.drop_index('ix_review_findings_cwe_id')
        batch_op.drop_index('ix_review_findings_rule_id')
        batch_op.drop_index('ix_review_findings_source')
        batch_op.drop_column('dismissal_reason')
        batch_op.drop_column('finding_status')
        batch_op.drop_column('owasp_category')
        batch_op.drop_column('cwe_id')
        batch_op.drop_column('rule_id')
        batch_op.drop_column('source')

