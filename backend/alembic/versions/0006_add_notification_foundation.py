"""0006_add_notification_foundation

Revision ID: 0006_notification_foundation
Revises: 0005_advanced_intelligence
Create Date: 2026-11-19 22:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0006_notification_foundation'
down_revision: Union[str, None] = '0005_advanced_intelligence'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create notifications table
    op.create_table(
        'notifications',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('recipient_user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('organization_id', sa.String(length=36), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=True),
        sa.Column('pull_request_id', sa.String(length=36), sa.ForeignKey('pull_requests.id', ondelete='SET NULL'), nullable=True),
        sa.Column('finding_id', sa.String(length=36), sa.ForeignKey('review_findings.id', ondelete='SET NULL'), nullable=True),
        sa.Column('event_type', sa.String(length=64), nullable=False),
        sa.Column('category', sa.String(length=32), nullable=False),
        sa.Column('severity', sa.String(length=16), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('source_module', sa.String(length=64), nullable=False, server_default='system'),
        sa.Column('action_url', sa.String(length=512), nullable=True),
        sa.Column('is_read', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_archived', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('idempotency_key', sa.String(length=128), nullable=True),
        sa.Column('delivery_status', sa.String(length=32), nullable=False, server_default='delivered'),
        sa.Column('details', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('recipient_user_id', 'idempotency_key', name='uq_notifications_recipient_idempotency'),
    )

    op.create_index('ix_notifications_recipient_user_id', 'notifications', ['recipient_user_id'])
    op.create_index('ix_notifications_organization_id', 'notifications', ['organization_id'])
    op.create_index('ix_notifications_repository_id', 'notifications', ['repository_id'])
    op.create_index('ix_notifications_pull_request_id', 'notifications', ['pull_request_id'])
    op.create_index('ix_notifications_finding_id', 'notifications', ['finding_id'])
    op.create_index('ix_notifications_event_type', 'notifications', ['event_type'])
    op.create_index('ix_notifications_category', 'notifications', ['category'])
    op.create_index('ix_notifications_severity', 'notifications', ['severity'])
    op.create_index('ix_notifications_is_read', 'notifications', ['is_read'])
    op.create_index('ix_notifications_is_archived', 'notifications', ['is_archived'])
    op.create_index('ix_notifications_idempotency_key', 'notifications', ['idempotency_key'])
    op.create_index('ix_notifications_user_unread', 'notifications', ['recipient_user_id', 'is_read', 'created_at'])
    op.create_index('ix_notifications_user_archived', 'notifications', ['recipient_user_id', 'is_archived', 'created_at'])
    op.create_index('ix_notifications_dedup', 'notifications', ['recipient_user_id', 'idempotency_key'])
    op.create_index('ix_notifications_org_category', 'notifications', ['organization_id', 'category', 'severity'])
    op.create_index('ix_notifications_retention', 'notifications', ['is_archived', 'category', 'severity', 'created_at'])

    # 2. Create notification_preferences table
    op.create_table(
        'notification_preferences',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('email_notifications_enabled', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('email_daily_digest', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('digest_frequency', sa.String(length=16), nullable=False, server_default='daily'),
        sa.Column('notify_critical_findings', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('notify_high_findings', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('notify_review_completed', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('notify_review_failed', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('notify_repo_sync', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('notify_webhook_failures', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('notify_ai_failures', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('user_id', name='uq_notification_preferences_user_id'),
    )
    op.create_index('ix_notification_preferences_user_id', 'notification_preferences', ['user_id'])


def downgrade() -> None:
    op.drop_table('notification_preferences')
    op.drop_table('notifications')
