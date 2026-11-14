"""0005_add_phase7_advanced_intelligence

Revision ID: 0005_advanced_intelligence
Revises: 0004_github_review_tracking
Create Date: 2026-11-14 20:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0005_advanced_intelligence'
down_revision: Union[str, None] = '0004_github_review_tracking'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Update review_configurations table with Phase 7 fields
    with op.batch_alter_table('review_configurations') as batch_op:
        batch_op.add_column(sa.Column('enabled_categories', sa.Text(), nullable=True, server_default='security,performance,architecture,bug,code_quality'))
        batch_op.add_column(sa.Column('ai_providers', sa.String(length=255), nullable=True, server_default='gemini'))
        batch_op.add_column(sa.Column('language_rules', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('strictness_level', sa.String(length=50), nullable=False, server_default='balanced'))

    # 2. Create fix_proposals table
    op.create_table(
        'fix_proposals',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('finding_id', sa.String(length=36), sa.ForeignKey('review_findings.id', ondelete='CASCADE'), nullable=False),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('pull_request_id', sa.String(length=36), sa.ForeignKey('pull_requests.id', ondelete='SET NULL'), nullable=True),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('original_snippet', sa.Text(), nullable=False),
        sa.Column('proposed_snippet', sa.Text(), nullable=False),
        sa.Column('diff_patch', sa.Text(), nullable=False),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('potential_side_effects', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('reviewed_by', sa.String(length=255), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('review_notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_fix_proposals_finding_id', 'fix_proposals', ['finding_id'])
    op.create_index('ix_fix_proposals_repository_id', 'fix_proposals', ['repository_id'])
    op.create_index('ix_fix_proposals_pull_request_id', 'fix_proposals', ['pull_request_id'])
    op.create_index('ix_fix_proposals_status', 'fix_proposals', ['status'])
    op.create_index('ix_fix_proposals_finding_status', 'fix_proposals', ['finding_id', 'status'])

    # 3. Create test_suggestions table
    op.create_table(
        'test_suggestions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('pull_request_id', sa.String(length=36), sa.ForeignKey('pull_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('review_id', sa.String(length=36), sa.ForeignKey('reviews.id', ondelete='SET NULL'), nullable=True),
        sa.Column('target_file', sa.String(length=500), nullable=False),
        sa.Column('target_function', sa.String(length=255), nullable=False),
        sa.Column('framework', sa.String(length=50), nullable=False, server_default='pytest'),
        sa.Column('test_code', sa.Text(), nullable=False),
        sa.Column('edge_cases_description', sa.Text(), nullable=False),
        sa.Column('security_considerations', sa.Text(), nullable=True),
        sa.Column('review_status', sa.String(length=50), nullable=False, server_default='draft'),
        sa.Column('reviewed_by', sa.String(length=255), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('feedback_notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_test_suggestions_repository_id', 'test_suggestions', ['repository_id'])
    op.create_index('ix_test_suggestions_pull_request_id', 'test_suggestions', ['pull_request_id'])
    op.create_index('ix_test_suggestions_review_id', 'test_suggestions', ['review_id'])
    op.create_index('ix_test_suggestions_review_status', 'test_suggestions', ['review_status'])
    op.create_index('ix_test_suggestions_pr_status', 'test_suggestions', ['pull_request_id', 'review_status'])

    # 4. Create mcp_audit_logs table
    op.create_table(
        'mcp_audit_logs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('caller_id', sa.String(length=255), nullable=False),
        sa.Column('tool_name', sa.String(length=100), nullable=False),
        sa.Column('permission_scope', sa.String(length=100), nullable=False),
        sa.Column('arguments_summary', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='success'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_mcp_audit_logs_caller_id', 'mcp_audit_logs', ['caller_id'])
    op.create_index('ix_mcp_audit_logs_tool_name', 'mcp_audit_logs', ['tool_name'])
    op.create_index('ix_mcp_audit_logs_status', 'mcp_audit_logs', ['status'])
    op.create_index('ix_mcp_audit_tool_caller', 'mcp_audit_logs', ['tool_name', 'caller_id'])


def downgrade() -> None:
    op.drop_table('mcp_audit_logs')
    op.drop_table('test_suggestions')
    op.drop_table('fix_proposals')

    with op.batch_alter_table('review_configurations') as batch_op:
        batch_op.drop_column('strictness_level')
        batch_op.drop_column('language_rules')
        batch_op.drop_column('ai_providers')
        batch_op.drop_column('enabled_categories')
