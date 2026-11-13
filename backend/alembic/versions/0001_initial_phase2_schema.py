"""0001_initial_phase2_schema

Revision ID: 0001_phase2
Revises: 
Create Date: 2026-11-13 22:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0001_phase2'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. organizations
    op.create_table(
        'organizations',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False, unique=True),
        sa.Column('billing_plan', sa.String(length=50), nullable=False, server_default='free'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_organizations_slug', 'organizations', ['slug'])
    op.create_index('ix_org_slug_active', 'organizations', ['slug', 'is_active'])

    # 2. users
    op.create_table(
        'users',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('email', sa.String(length=255), nullable=False, unique=True),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=True),
        sa.Column('role', sa.String(length=50), nullable=False, server_default='member'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('is_superuser', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('organization_id', sa.String(length=36), sa.ForeignKey('organizations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_index('ix_users_organization_id', 'users', ['organization_id'])
    op.create_index('ix_users_org_role', 'users', ['organization_id', 'role'])

    # 3. github_installations
    op.create_table(
        'github_installations',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('installation_id', sa.BigInteger(), nullable=False, unique=True),
        sa.Column('organization_id', sa.String(length=36), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('account_login', sa.String(length=255), nullable=False),
        sa.Column('account_type', sa.String(length=50), nullable=False, server_default='Organization'),
        sa.Column('repository_selection', sa.String(length=50), nullable=False, server_default='all'),
        sa.Column('access_tokens_url', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_github_installations_installation_id', 'github_installations', ['installation_id'])
    op.create_index('ix_github_installations_organization_id', 'github_installations', ['organization_id'])
    op.create_index('ix_gh_install_org', 'github_installations', ['organization_id', 'is_active'])

    # 4. repositories
    op.create_table(
        'repositories',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('github_repo_id', sa.BigInteger(), nullable=False, unique=True),
        sa.Column('organization_id', sa.String(length=36), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('installation_id', sa.String(length=36), sa.ForeignKey('github_installations.id', ondelete='SET NULL'), nullable=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False, unique=True),
        sa.Column('owner_login', sa.String(length=255), nullable=False),
        sa.Column('is_private', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('default_branch', sa.String(length=100), nullable=False, server_default='main'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_repositories_github_repo_id', 'repositories', ['github_repo_id'])
    op.create_index('ix_repositories_organization_id', 'repositories', ['organization_id'])
    op.create_index('ix_repositories_installation_id', 'repositories', ['installation_id'])
    op.create_index('ix_repositories_full_name', 'repositories', ['full_name'])
    op.create_index('ix_repos_org_active', 'repositories', ['organization_id', 'is_active'])

    # 5. pull_requests
    op.create_table(
        'pull_requests',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('github_pr_id', sa.BigInteger(), nullable=True, unique=True),
        sa.Column('pr_number', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('author_login', sa.String(length=255), nullable=False),
        sa.Column('source_branch', sa.String(length=255), nullable=False),
        sa.Column('target_branch', sa.String(length=255), nullable=False),
        sa.Column('state', sa.String(length=50), nullable=False, server_default='open'),
        sa.Column('head_sha', sa.String(length=64), nullable=False),
        sa.Column('base_sha', sa.String(length=64), nullable=False),
        sa.Column('diff_url', sa.String(length=500), nullable=True),
        sa.Column('created_in_github_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('repository_id', 'pr_number', name='uq_repo_pr_number')
    )
    op.create_index('ix_pull_requests_repository_id', 'pull_requests', ['repository_id'])
    op.create_index('ix_pull_requests_pr_number', 'pull_requests', ['pr_number'])
    op.create_index('ix_pr_repo_state', 'pull_requests', ['repository_id', 'state'])

    # 6. pull_request_files
    op.create_table(
        'pull_request_files',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pull_request_id', sa.String(length=36), sa.ForeignKey('pull_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('filename', sa.String(length=500), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='modified'),
        sa.Column('additions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('deletions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('changes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('patch', sa.Text(), nullable=True),
        sa.Column('blob_url', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_pull_request_files_pull_request_id', 'pull_request_files', ['pull_request_id'])
    op.create_index('ix_pull_request_files_filename', 'pull_request_files', ['filename'])
    op.create_index('ix_pr_files_name', 'pull_request_files', ['pull_request_id', 'filename'])

    # 7. reviews
    op.create_table(
        'reviews',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pull_request_id', sa.String(length=36), sa.ForeignKey('pull_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('triggered_by_user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('commit_sha', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('conclusion', sa.String(length=50), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('duration_ms', sa.BigInteger(), nullable=True),
        sa.Column('total_findings', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('critical_findings', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('high_findings', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_reviews_pull_request_id', 'reviews', ['pull_request_id'])
    op.create_index('ix_reviews_repository_id', 'reviews', ['repository_id'])
    op.create_index('ix_reviews_triggered_by_user_id', 'reviews', ['triggered_by_user_id'])
    op.create_index('ix_reviews_pr_status', 'reviews', ['pull_request_id', 'status'])
    op.create_index('ix_reviews_repo_status', 'reviews', ['repository_id', 'status'])

    # 8. review_findings
    op.create_table(
        'review_findings',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('review_id', sa.String(length=36), sa.ForeignKey('reviews.id', ondelete='CASCADE'), nullable=False),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('line_start', sa.Integer(), nullable=False),
        sa.Column('line_end', sa.Integer(), nullable=False),
        sa.Column('severity', sa.String(length=50), nullable=False, server_default='medium'),
        sa.Column('category', sa.String(length=50), nullable=False, server_default='code_quality'),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('remediation_snippet', sa.Text(), nullable=True),
        sa.Column('confidence_score', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('is_resolved', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_review_findings_review_id', 'review_findings', ['review_id'])
    op.create_index('ix_review_findings_repository_id', 'review_findings', ['repository_id'])
    op.create_index('ix_review_findings_file_path', 'review_findings', ['file_path'])
    op.create_index('ix_review_findings_severity', 'review_findings', ['severity'])
    op.create_index('ix_review_findings_category', 'review_findings', ['category'])
    op.create_index('ix_review_findings_is_resolved', 'review_findings', ['is_resolved'])
    op.create_index('ix_findings_sev_cat', 'review_findings', ['severity', 'category'])
    op.create_index('ix_findings_review_file', 'review_findings', ['review_id', 'file_path'])

    # 9. ai_providers
    op.create_table(
        'ai_providers',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('organization_id', sa.String(length=36), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True),
        sa.Column('provider_name', sa.String(length=50), nullable=False),
        sa.Column('model_name', sa.String(length=100), nullable=False),
        sa.Column('api_base_url', sa.String(length=500), nullable=True),
        sa.Column('encrypted_api_key', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_ai_providers_organization_id', 'ai_providers', ['organization_id'])
    op.create_index('ix_ai_provider_active', 'ai_providers', ['provider_name', 'is_active'])

    # 10. review_configurations
    op.create_table(
        'review_configurations',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), unique=True, nullable=False),
        sa.Column('auto_review_enabled', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('rules_profile', sa.String(length=50), nullable=False, server_default='strict'),
        sa.Column('min_severity_to_comment', sa.String(length=50), nullable=False, server_default='low'),
        sa.Column('ignore_paths', sa.Text(), nullable=True),
        sa.Column('max_files_limit', sa.Integer(), nullable=False, server_default='100'),
        sa.Column('custom_instructions', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_review_configurations_repository_id', 'review_configurations', ['repository_id'])

    # 11. review_jobs
    op.create_table(
        'review_jobs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('repository_id', sa.String(length=36), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('pull_request_id', sa.String(length=36), sa.ForeignKey('pull_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('review_id', sa.String(length=36), sa.ForeignKey('reviews.id', ondelete='SET NULL'), nullable=True),
        sa.Column('celery_task_id', sa.String(length=100), nullable=True, unique=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='queued'),
        sa.Column('attempt_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_review_jobs_repository_id', 'review_jobs', ['repository_id'])
    op.create_index('ix_review_jobs_pull_request_id', 'review_jobs', ['pull_request_id'])
    op.create_index('ix_review_jobs_review_id', 'review_jobs', ['review_id'])
    op.create_index('ix_review_jobs_celery_task_id', 'review_jobs', ['celery_task_id'])
    op.create_index('ix_review_jobs_status', 'review_jobs', ['status'])
    op.create_index('ix_review_jobs_status_repo', 'review_jobs', ['repository_id', 'status'])

    # 12. audit_logs
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('organization_id', sa.String(length=36), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('resource_type', sa.String(length=50), nullable=False),
        sa.Column('resource_id', sa.String(length=100), nullable=True),
        sa.Column('details', sa.Text(), nullable=True),
        sa.Column('ip_address', sa.String(length=45), nullable=True),
        sa.Column('user_agent', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_audit_logs_organization_id', 'audit_logs', ['organization_id'])
    op.create_index('ix_audit_logs_user_id', 'audit_logs', ['user_id'])
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_resource_type', 'audit_logs', ['resource_type'])
    op.create_index('ix_audit_logs_action_created', 'audit_logs', ['action', 'created_at'])


def downgrade() -> None:
    op.drop_table('audit_logs')
    op.drop_table('review_jobs')
    op.drop_table('review_configurations')
    op.drop_table('ai_providers')
    op.drop_table('review_findings')
    op.drop_table('reviews')
    op.drop_table('pull_request_files')
    op.drop_table('pull_requests')
    op.drop_table('repositories')
    op.drop_table('github_installations')
    op.drop_table('users')
    op.drop_table('organizations')

