"""AI usage API: cost/latency per review and per organization, quality vs benchmark (Issue #117)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.ai_benchmark_run import AIBenchmarkRun
from app.models.ai_call_event import AICallEvent
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.services.ai_usage_service import percentile

ORG_A = "test-org-id"  # matches the admin in conftest.auth_headers
ORG_B = "org-b-usage"


def _headers(role: str, org: str, subject: str = "u") -> dict:
    token = create_access_token(subject=f"{subject}-{role}-{org}", role=role, organization_id=org)
    return {"Authorization": f"Bearer {token}"}


async def _seed_org(db: AsyncSession, org_id: str, suffix: str, github_id: int) -> Review:
    org = Organization(id=org_id, name=f"Org {suffix}", slug=f"org-{suffix}")
    repo = Repository(
        id=f"repo-{suffix}",
        organization_id=org_id,
        github_repo_id=github_id,
        name=f"repo-{suffix}",
        full_name=f"acme/repo-{suffix}",
        owner_login="acme",
    )
    pr = PullRequest(
        id=f"pr-{suffix}",
        repository_id=repo.id,
        pr_number=7,
        title=f"PR {suffix}",
        author_login="dev",
        source_branch="feature",
        target_branch="main",
        head_sha="h",
        base_sha="b",
    )
    review = Review(
        id=f"rev-{suffix}",
        repository_id=repo.id,
        pull_request_id=pr.id,
        commit_sha="h",
        status="completed",
    )
    db.add_all([org, repo, pr, review])
    await db.commit()
    return review


def _event(
    org_id: Optional[str],
    review_id: Optional[str],
    *,
    provider: str = "anthropic",
    model: str = "claude-sonnet-4-5",
    outcome: str = "success",
    cost: Optional[str] = "0.010000",
    pricing_status: str = "priced",
    latency: int = 1000,
    is_fallback: bool = False,
    operation: str = "review",
    error_category: Optional[str] = None,
    age: timedelta = timedelta(hours=1),
    tokens: Optional[int] = 1000,
) -> AICallEvent:
    return AICallEvent(
        created_at=datetime.now(timezone.utc) - age,
        organization_id=org_id,
        review_id=review_id,
        operation=operation,
        provider=provider,
        model=model,
        outcome=outcome,
        error_category=error_category,
        is_fallback=is_fallback,
        input_tokens=tokens,
        output_tokens=tokens // 10 if tokens else None,
        cost_usd=Decimal(cost) if cost is not None else None,
        pricing_status=pricing_status,
        latency_ms=latency,
    )


@pytest.fixture
async def seeded(db_session: AsyncSession):
    review_a = await _seed_org(db_session, ORG_A, "a", 5001)
    review_b = await _seed_org(db_session, ORG_B, "b", 5002)
    db_session.add_all(
        [
            # Org A, review A: primary fails (rate limited), fallback succeeds; one unpriced call.
            _event(ORG_A, review_a.id, outcome="error", cost=None, error_category="rate_limited", latency=200),
            _event(ORG_A, review_a.id, provider="openai", model="gpt-5", is_fallback=True, cost="0.020000", latency=3000),
            _event(ORG_A, review_a.id, model="mystery-model", cost=None, pricing_status="unpriced", latency=1500),
            _event(ORG_A, review_a.id, outcome="skipped_circuit_open", cost=None, pricing_status="free", latency=0),
            # Org A, fix suggestion with no review.
            _event(ORG_A, None, operation="fix_suggestion", cost="0.005000", latency=800),
            # Org A, outside the 7-day window but inside 30 days.
            _event(ORG_A, review_a.id, cost="1.000000", age=timedelta(days=10)),
            # Org B: must never appear in Org A's numbers.
            _event(ORG_B, review_b.id, cost="9.000000", latency=9000),
        ]
    )
    await db_session.commit()
    return review_a, review_b


# ── organization summary ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_summary_aggregates_only_the_callers_organization(client: AsyncClient, seeded, auth_headers):
    resp = await client.get("/api/v1/ai-usage/summary?days=7", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    totals = body["totals"]

    # 4 real attempts in 7 days (error, fallback success, unpriced success, fix suggestion); skip excluded.
    assert totals["calls"] == 4
    assert totals["failed_calls"] == 1
    assert totals["skipped_calls"] == 1
    assert totals["successful_calls"] == 3
    assert totals["fallback_calls"] == 1
    assert totals["unpriced_calls"] == 1
    assert totals["cost_usd"] == pytest.approx(0.025)  # fallback 0.02 + fix suggestion 0.005; error/unpriced add nothing
    assert totals["error_rate"] == pytest.approx(0.25)
    assert totals["fallback_rate"] == pytest.approx(round(1 / 3, 4))
    # Org B's $9 call and its 9s latency never leak in.
    assert totals["p95_latency_ms"] <= 3000

    models = {(m["provider"], m["model"]): m for m in body["by_model"]}
    assert models[("anthropic", "mystery-model")]["cost_usd"] is None  # unpriced, never $0
    assert models[("openai", "gpt-5")]["cost_usd"] == pytest.approx(0.02)
    ops = {o["operation"]: o for o in body["by_operation"]}
    assert set(ops) == {"review", "fix_suggestion"}
    assert sum(d["calls"] for d in body["daily"]) == 4


@pytest.mark.asyncio
async def test_window_controls_what_is_counted(client: AsyncClient, seeded, auth_headers):
    week = (await client.get("/api/v1/ai-usage/summary?days=7", headers=auth_headers)).json()
    month = (await client.get("/api/v1/ai-usage/summary?days=30", headers=auth_headers)).json()
    assert month["totals"]["calls"] == week["totals"]["calls"] + 1
    assert month["totals"]["cost_usd"] == pytest.approx(week["totals"]["cost_usd"] + 1.0)


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["days=0", "days=91", "days=abc"])
async def test_summary_rejects_out_of_range_window(client: AsyncClient, auth_headers, query):
    resp = await client.get(f"/api/v1/ai-usage/summary?{query}", headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/summary", "/reviews", "/models"])
@pytest.mark.parametrize("role", ["member", "viewer"])
async def test_org_usage_is_admin_only(client: AsyncClient, seeded, path, role):
    resp = await client.get(f"/api/v1/ai-usage{path}", headers=_headers(role, ORG_A))
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_org_usage_requires_authentication(client: AsyncClient):
    resp = await client.get("/api/v1/ai-usage/summary")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_empty_organization_returns_zeroes_not_errors(client: AsyncClient, auth_headers):
    body = (await client.get("/api/v1/ai-usage/summary", headers=auth_headers)).json()
    assert body["totals"]["calls"] == 0
    assert body["totals"]["cost_usd"] is None
    assert body["totals"]["error_rate"] is None
    assert body["by_model"] == [] and body["daily"] == []


# ── top reviews ────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_top_reviews_ranks_by_cost_with_pr_context(client: AsyncClient, seeded, auth_headers):
    resp = await client.get("/api/v1/ai-usage/reviews?days=30", headers=auth_headers)
    assert resp.status_code == 200
    rows = resp.json()
    assert [r["review_id"] for r in rows] == ["rev-a"]
    row = rows[0]
    assert row["pr_number"] == 7 and row["repository_name"] == "acme/repo-a"
    assert row["cost_usd"] == pytest.approx(1.02)
    assert row["failed_calls"] == 1 and row["fallback_calls"] == 1 and row["unpriced_calls"] == 1


@pytest.mark.asyncio
async def test_top_reviews_limit_is_bounded(client: AsyncClient, auth_headers):
    assert (await client.get("/api/v1/ai-usage/reviews?limit=51", headers=auth_headers)).status_code == 422


# ── per review ─────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_review_usage_visible_to_member_of_same_org(client: AsyncClient, seeded):
    resp = await client.get("/api/v1/reviews/rev-a/ai-usage", headers=_headers("member", ORG_A))
    assert resp.status_code == 200
    body = resp.json()
    assert body["review_id"] == "rev-a"
    assert body["totals"]["calls"] == 4  # includes the 10-day-old attempt: no window for a single review
    assert body["totals"]["cost_usd"] == pytest.approx(1.02)
    assert len(body["calls"]) == 5
    outcomes = [c["outcome"] for c in body["calls"]]
    assert "skipped_circuit_open" in outcomes and "error" in outcomes
    error = next(c for c in body["calls"] if c["outcome"] == "error")
    assert error["error_category"] == "rate_limited"
    assert body["truncated"] is False


@pytest.mark.asyncio
async def test_review_usage_blocked_across_organizations(client: AsyncClient, seeded):
    resp = await client.get("/api/v1/reviews/rev-a/ai-usage", headers=_headers("admin", ORG_B))
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_review_usage_for_unknown_review_is_404(client: AsyncClient, auth_headers):
    assert (await client.get("/api/v1/reviews/nope/ai-usage", headers=auth_headers)).status_code == 404


@pytest.mark.asyncio
async def test_review_usage_exposes_no_free_text(client: AsyncClient, seeded, auth_headers):
    body = (await client.get("/api/v1/reviews/rev-a/ai-usage", headers=auth_headers)).json()
    allowed = {
        "id", "created_at", "operation", "provider", "model", "outcome", "error_category", "http_status",
        "cache_status", "is_fallback", "failover_position", "job_attempt", "input_tokens", "output_tokens",
        "cost_usd", "pricing_status", "latency_ms",
    }  # fmt: skip
    for call in body["calls"]:
        assert set(call) == allowed


# ── quality vs benchmark ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_model_quality_correlates_production_triage_with_latest_benchmark(
    client: AsyncClient, db_session: AsyncSession, seeded, auth_headers
):
    review_a, review_b = seeded
    common = {"severity": "high", "file_path": "a.py", "line_start": 1, "line_end": 1, "message": "m"}
    db_session.add_all(
        [
            ReviewFinding(review_id=review_a.id, repository_id="repo-a", title="t1", ai_provider="anthropic",
                          ai_model="claude-sonnet-4-5", finding_status="confirmed", **common),
            ReviewFinding(review_id=review_a.id, repository_id="repo-a", title="t2", ai_provider="anthropic",
                          ai_model="claude-sonnet-4-5", finding_status="confirmed", **common),
            ReviewFinding(review_id=review_a.id, repository_id="repo-a", title="t3", ai_provider="anthropic",
                          ai_model="claude-sonnet-4-5", finding_status="dismissed_false_positive", **common),
            ReviewFinding(review_id=review_a.id, repository_id="repo-a", title="static", **common),
            # Org B finding for the same model must not count.
            ReviewFinding(review_id=review_b.id, repository_id="repo-b", title="tb", ai_provider="anthropic",
                          ai_model="claude-sonnet-4-5", finding_status="dismissed_false_positive", **common),
            AIBenchmarkRun(provider="anthropic", model="claude-sonnet-4-5", mode="ai", dataset_version="v-old",
                           case_count=10, precision=0.5, recall=0.5, f1_score=0.5, false_positive_rate=0.5,
                           passed_gates=False, created_at=datetime.now(timezone.utc) - timedelta(days=3)),
            AIBenchmarkRun(provider="anthropic", model="claude-sonnet-4-5", mode="ai", dataset_version="v-new",
                           case_count=16, precision=0.9, recall=0.8, f1_score=0.85, false_positive_rate=0.1,
                           passed_gates=True),
        ]
    )  # fmt: skip
    await db_session.commit()

    resp = await client.get("/api/v1/ai-usage/models?days=30", headers=auth_headers)
    assert resp.status_code == 200
    models = {(m["provider"], m["model"]): m for m in resp.json()["models"]}

    sonnet = models[("anthropic", "claude-sonnet-4-5")]
    assert sonnet["findings"] == 3
    assert sonnet["confirmed_findings"] == 2 and sonnet["dismissed_false_positives"] == 1
    assert sonnet["false_positive_rate"] == pytest.approx(0.3333)
    assert sonnet["accuracy"] == pytest.approx(0.6667)
    assert sonnet["benchmark"]["dataset_version"] == "v-new"
    assert sonnet["benchmark"]["f1_score"] == pytest.approx(0.85)
    # Review calls for this model: the error (7d) and the 10-day-old success.
    assert sonnet["review_calls"] == 2 and sonnet["reviews"] == 1
    assert sonnet["avg_cost_per_review_usd"] == pytest.approx(1.0)

    gpt = models[("openai", "gpt-5")]
    assert gpt["findings"] == 0 and gpt["benchmark"] is None
    assert ("anthropic", "mystery-model") in models
    assert models[("anthropic", "mystery-model")]["cost_usd"] is None


def test_percentile_nearest_rank():
    assert percentile([], 95) is None
    assert percentile([5], 95) == 5
    assert percentile(list(range(1, 101)), 95) == 95
    assert percentile([10, 1, 5], 50) == 5
