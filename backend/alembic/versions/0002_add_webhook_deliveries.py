"""0002_add_webhook_deliveries

Revision ID: 0002_webhooks
Revises: 0001_phase2
Create Date: 2026-11-13 23:07:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0002_webhooks'
down_revision: Union[str, None] = '0001_phase2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'webhook_deliveries',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('delivery_id', sa.String(length=100), nullable=False, unique=True),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('action', sa.String(length=100), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='processed'),
        sa.Column('payload', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_webhook_deliveries_delivery_id', 'webhook_deliveries', ['delivery_id'])
    op.create_index('ix_webhook_deliveries_event_type', 'webhook_deliveries', ['event_type'])
    op.create_index('ix_webhook_deliveries_action', 'webhook_deliveries', ['action'])
    op.create_index('ix_webhook_event_action', 'webhook_deliveries', ['event_type', 'action'])


def downgrade() -> None:
    op.drop_table('webhook_deliveries')
