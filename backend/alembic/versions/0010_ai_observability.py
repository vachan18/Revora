"""0010_ai_observability

AI provider cost, latency and quality observability (Issue #117):

* ai_call_events: one row per provider attempt (provider, model, tokens, estimated
  cost, latency, outcome, failover position), correlated to org/review/job.
  No free-text columns: prompts, responses and provider error text are never stored.
* organization_ai_budgets: per-organization monthly budget and alert thresholds.
* ai_benchmark_runs: persisted review-quality benchmark results per provider/model.
* review_findings.ai_provider / ai_model: which model produced an AI finding.

Purely additive: new tables and nullable columns only, so the previous release keeps
working against the upgraded schema and rollback is a clean drop.

Revision ID: 0010_ai_observability
Revises: 0009_finding_identity
Create Date: 2026-11-21 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010_ai_observability"
down_revision: Union[str, None] = "0009_finding_identity"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_call_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "organization_id",
            sa.String(length=36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("review_id", sa.String(length=36), sa.ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "repository_id",
            sa.String(length=36),
            sa.ForeignKey("repositories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("review_job_id", sa.String(length=36), nullable=True),
        sa.Column("job_attempt", sa.Integer(), nullable=True),
        sa.Column("benchmark_run_id", sa.String(length=36), nullable=True),
        sa.Column("operation", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("failover_chain_id", sa.String(length=36), nullable=True),
        sa.Column("failover_position", sa.Integer(), nullable=True),
        sa.Column("is_fallback", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("error_category", sa.String(length=32), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("cache_status", sa.String(length=32), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("cost_usd", sa.Numeric(14, 6), nullable=True),
        sa.Column("pricing_status", sa.String(length=16), nullable=False),
        sa.Column("pricing_version", sa.String(length=32), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_ai_call_events_org_created", "ai_call_events", ["organization_id", "created_at"])
    op.create_index("ix_ai_call_events_review", "ai_call_events", ["review_id"])
    op.create_index("ix_ai_call_events_benchmark_run_id", "ai_call_events", ["benchmark_run_id"])

    op.create_table(
        "organization_ai_budgets",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(length=36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("monthly_budget_usd", sa.Numeric(12, 2), nullable=False),
        sa.Column("warning_threshold_pct", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("critical_threshold_pct", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "updated_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", name="uq_organization_ai_budgets_organization_id"),
    )

    op.create_table(
        "ai_benchmark_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("precision", sa.Float(), nullable=False),
        sa.Column("recall", sa.Float(), nullable=False),
        sa.Column("f1_score", sa.Float(), nullable=False),
        sa.Column("false_positive_rate", sa.Float(), nullable=False),
        sa.Column("passed_gates", sa.Boolean(), nullable=False),
        sa.Column("total_input_tokens", sa.Integer(), nullable=True),
        sa.Column("total_output_tokens", sa.Integer(), nullable=True),
        sa.Column("total_cost_usd", sa.Numeric(14, 6), nullable=True),
        sa.Column("avg_latency_ms", sa.Integer(), nullable=True),
        sa.Column("git_sha", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_ai_benchmark_runs_model_created", "ai_benchmark_runs", ["provider", "model", "created_at"]
    )

    with op.batch_alter_table("review_findings") as batch_op:
        batch_op.add_column(sa.Column("ai_provider", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("ai_model", sa.String(length=100), nullable=True))
        batch_op.create_index("ix_review_findings_ai_model", ["ai_model"])


def downgrade() -> None:
    with op.batch_alter_table("review_findings") as batch_op:
        batch_op.drop_index("ix_review_findings_ai_model")
        batch_op.drop_column("ai_model")
        batch_op.drop_column("ai_provider")

    op.drop_index("ix_ai_benchmark_runs_model_created", table_name="ai_benchmark_runs")
    op.drop_table("ai_benchmark_runs")
    op.drop_table("organization_ai_budgets")
    op.drop_index("ix_ai_call_events_benchmark_run_id", table_name="ai_call_events")
    op.drop_index("ix_ai_call_events_review", table_name="ai_call_events")
    op.drop_index("ix_ai_call_events_org_created", table_name="ai_call_events")
    op.drop_table("ai_call_events")
