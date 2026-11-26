"""Per-call AI telemetry: recording, failover visibility, pricing, persistence and redaction (#117)."""

import asyncio
import json
import logging
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.core.config import Settings, settings
from app.core.exceptions import RevoraException
from app.models.ai_call_event import AICallEvent
from app.models.review_finding import ReviewFinding
from app.review_engine import pricing
from app.review_engine.failover import FailoverProviderRouter
from app.review_engine.orchestrator import ReviewOrchestrator
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.base import PROVIDER_HTTP_ERROR_CODE
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.schemas import ParsedFileDiff
from app.review_engine.telemetry import (
    ERR_AUTH,
    ERR_CONNECTION,
    ERR_OTHER,
    ERR_PROVIDER,
    ERR_RATE_LIMITED,
    ERR_SERVER,
    ERR_TIMEOUT,
    OP_REVIEW,
    OUTCOME_CACHE_HIT,
    OUTCOME_ERROR,
    OUTCOME_SKIPPED_CIRCUIT_OPEN,
    OUTCOME_SUCCESS,
    ai_call_scope,
    classify_error,
    instrumented_generate,
    persist_ai_calls,
)
from app.services import review_job_runner as runner
from app.services.github_review_publisher import GitHubReviewPublisher
from tests.test_durable_review_jobs import GitHubMocks, make_job, reload_job

FAKE_KEY = "sk-ant-api03-" + "Q" * 40
PROMPT_SECRET = "PROMPT_BODY_def_charge(card_number)"


class NamedMock(MockAIProvider):
    """Mock provider with a configurable name and optional failure."""

    def __init__(self, name: str, model_name: str = "m-1", error: Exception | None = None, **kw):
        super().__init__(model_name=model_name, **kw)
        self._name = name
        self._error = error

    @property
    def provider_name(self) -> str:
        return self._name

    async def complete(self, *args, **kwargs):
        if self._error is not None:
            raise self._error
        return await super().complete(*args, **kwargs)


@pytest.fixture(autouse=True)
def _fresh_prices(monkeypatch):
    monkeypatch.setattr(settings, "AI_MODEL_PRICING_JSON", None)
    pricing.reset_price_cache()
    yield
    pricing.reset_price_cache()


# --------------------------------------------------------------------------------------------
# Recording
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_success_is_recorded_with_usage_cost_and_context():
    provider = NamedMock("anthropic", model_name="claude-sonnet-5-5", canned_response="x" * 400)
    async with ai_call_scope(OP_REVIEW, organization_id="org-1", review_id="rev-1", job_attempt=2) as scope:
        text = await instrumented_generate(provider, "p" * 4000)

    assert text == "x" * 400
    [rec] = scope.records
    assert (rec.provider, rec.model, rec.outcome) == ("anthropic", "claude-sonnet-5-5", OUTCOME_SUCCESS)
    assert (rec.input_tokens, rec.output_tokens) == (1000, 100)
    # 1000 * $2/M + 100 * $10/M
    assert rec.cost_usd == Decimal("0.003000")
    assert rec.pricing_status == "priced"
    assert rec.context.organization_id == "org-1" and rec.context.job_attempt == 2
    assert rec.latency_ms >= 0


@pytest.mark.asyncio
async def test_calls_outside_a_scope_are_not_collected_and_do_not_fail():
    assert await instrumented_generate(MockAIProvider(canned_response="ok"), "p") == "ok"


@pytest.mark.asyncio
async def test_error_is_recorded_with_category_and_reraised():
    err = RevoraException("Groq API returned HTTP 429", code=PROVIDER_HTTP_ERROR_CODE, status_code=429)
    provider = NamedMock("groq", model_name="llama-3.3-70b-versatile", error=err)
    async with ai_call_scope(OP_REVIEW) as scope:
        with pytest.raises(RevoraException):
            await instrumented_generate(provider, "p")

    [rec] = scope.records
    assert rec.outcome == OUTCOME_ERROR
    assert (rec.error_category, rec.http_status) == (ERR_RATE_LIMITED, 429)
    assert rec.cost_usd is None and rec.input_tokens is None


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (httpx.ReadTimeout("t"), (ERR_TIMEOUT, None)),
        (asyncio.TimeoutError(), (ERR_TIMEOUT, None)),
        (httpx.ConnectError("c"), (ERR_CONNECTION, None)),
        (RevoraException("x", code=PROVIDER_HTTP_ERROR_CODE, status_code=401), (ERR_AUTH, 401)),
        (RevoraException("x", code=PROVIDER_HTTP_ERROR_CODE, status_code=503), (ERR_SERVER, 503)),
        (RevoraException("x", code=PROVIDER_HTTP_ERROR_CODE, status_code=400), ("client_error", 400)),
        (RevoraException("KEY is not configured", status_code=500), (ERR_PROVIDER, None)),
        (ValueError("boom"), (ERR_OTHER, None)),
    ],
)
def test_classify_error(exc, expected):
    assert classify_error(exc) == expected


@pytest.mark.asyncio
async def test_scope_reaches_concurrent_agent_tasks():
    orchestrator = ReviewOrchestrator(provider=MockAIProvider(canned_response=json.dumps({"findings": []})))
    file_diff = ParsedFileDiff(file_path="a.py", status="modified", hunks=[], additions=1, deletions=0)
    async with ai_call_scope(OP_REVIEW, review_id="rev-gather") as scope:
        await orchestrator.execute_multi_agent_review([file_diff])

    assert len(scope.records) == 4
    assert {r.context.review_id for r in scope.records} == {"rev-gather"}


# --------------------------------------------------------------------------------------------
# Failover visibility
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_failover_records_every_attempt_in_one_chain():
    primary = NamedMock("primary", error=RuntimeError("down"))
    secondary = NamedMock("secondary", canned_response="ok")
    router = FailoverProviderRouter(
        providers=[primary, secondary], priority_order=["primary", "secondary"], allow_mock_fallback=False
    )
    async with ai_call_scope(OP_REVIEW) as scope:
        result = await router.execute_with_failover(lambda p: instrumented_generate(p, "p"), "primary")

    assert result.provider_used == "secondary" and result.fallback_occurred
    first, second = scope.records
    assert (first.provider, first.outcome, first.failover_position, first.is_fallback) == ("primary", OUTCOME_ERROR, 0, False)
    assert (second.provider, second.outcome, second.failover_position, second.is_fallback) == (
        "secondary",
        OUTCOME_SUCCESS,
        1,
        True,
    )
    assert first.failover_chain_id == second.failover_chain_id is not None


@pytest.mark.asyncio
async def test_open_circuit_is_recorded_as_skipped():
    primary = NamedMock("primary", model_name="p-model", canned_response="ok")
    secondary = NamedMock("secondary", canned_response="ok")
    router = FailoverProviderRouter(
        providers=[primary, secondary], priority_order=["primary", "secondary"], allow_mock_fallback=False
    )
    for _ in range(router.circuit_breaker.failure_threshold):
        router.circuit_breaker.record_failure("primary")

    async with ai_call_scope(OP_REVIEW) as scope:
        await router.execute_with_failover(lambda p: instrumented_generate(p, "p"), "primary")

    skipped, used = scope.records
    assert (skipped.provider, skipped.model, skipped.outcome, skipped.latency_ms) == (
        "primary",
        "p-model",
        OUTCOME_SKIPPED_CIRCUIT_OPEN,
        0,
    )
    assert used.provider == "secondary" and used.is_fallback


@pytest.mark.asyncio
async def test_mock_fallback_after_total_failure_is_visible_as_degraded():
    primary = NamedMock("primary", error=RuntimeError("down"))
    router = FailoverProviderRouter(providers=[primary, MockAIProvider()], priority_order=["primary"])
    async with ai_call_scope(OP_REVIEW) as scope:
        result = await router.execute_with_failover(lambda p: instrumented_generate(p, "p"), "primary")

    assert result.provider_used == "mock"
    mock_rec = scope.records[-1]
    assert (mock_rec.provider, mock_rec.outcome, mock_rec.is_fallback) == ("mock", OUTCOME_SUCCESS, True)


# --------------------------------------------------------------------------------------------
# Pricing
# --------------------------------------------------------------------------------------------


def test_longest_prefix_wins_and_dated_snapshots_resolve():
    assert pricing.estimate_cost("openai", "gpt-4o-mini-2024-07-18", 1_000_000, 0) == (Decimal("0.150000"), "priced")
    assert pricing.estimate_cost("openai", "gpt-4o-2024-08-06", 1_000_000, 0) == (Decimal("2.500000"), "priced")
    assert pricing.estimate_cost("anthropic", "claude-opus-5-5", 0, 1_000_000)[0] == Decimal("20.000000")
    assert pricing.estimate_cost("anthropic", "claude-opus-5", 0, 1_000_000)[0] == Decimal("25.000000")


def test_unknown_model_is_unpriced_not_free():
    assert pricing.estimate_cost("gemini", "gemini-1.5-pro", 500, 500) == (None, "unpriced")
    assert pricing.estimate_cost("ollama", "llama3", 500, 500) == (Decimal(0), "free")
    assert pricing.estimate_cost("openai", "gpt-4o", None, None) == (None, "no_usage")


def test_pricing_override_extends_and_replaces_defaults(monkeypatch):
    monkeypatch.setattr(
        settings,
        "AI_MODEL_PRICING_JSON",
        json.dumps({"gemini": {"gemini-1.5-pro": {"input": 1.25, "output": 5}}, "openai": {"gpt-4o": {"input": 1, "output": 1}}}),
    )
    pricing.reset_price_cache()
    assert pricing.estimate_cost("gemini", "gemini-1.5-pro", 1_000_000, 1_000_000)[0] == Decimal("6.250000")
    assert pricing.estimate_cost("openai", "gpt-4o", 1_000_000, 0)[0] == Decimal("1.000000")
    assert pricing.estimate_cost("openai", "gpt-4o-mini", 1_000_000, 0)[0] == Decimal("0.150000")


@pytest.mark.parametrize(
    "raw",
    [
        "{not json",
        "[]",
        '{"openai": []}',
        '{"openai": {"gpt-4o": {"input": -1, "output": 1}}}',
        '{"openai": {"gpt-4o": {"input": "abc", "output": 1}}}',
        '{"openai": {"gpt-4o": {"input": 1}}}',
        '{"openai": {"gpt-4o": {"input": 1, "output": 1e9}}}',
        '{"openai": {"gpt-4o": {"input": true, "output": 1}}}',
    ],
)
def test_invalid_pricing_override_is_rejected_at_startup(raw):
    with pytest.raises(pricing.PricingConfigError):
        pricing.parse_pricing_overrides(raw)
    with pytest.raises(ValidationError):
        Settings(AI_MODEL_PRICING_JSON=raw)


# --------------------------------------------------------------------------------------------
# Persistence and redaction
# --------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_persist_writes_rows_once(db_session):
    async with ai_call_scope(OP_REVIEW) as scope:
        await instrumented_generate(MockAIProvider(canned_response="ok"), "p")
        await instrumented_generate(MockAIProvider(canned_response="ok"), "p")

    assert await persist_ai_calls(db_session, scope) is True
    assert await persist_ai_calls(db_session, scope) is False
    rows = (await db_session.execute(select(AICallEvent))).scalars().all()
    assert len(rows) == 2 and {r.provider for r in rows} == {"mock"}


@pytest.mark.asyncio
async def test_persist_failure_never_raises(db_session):
    async with ai_call_scope(OP_REVIEW) as scope:
        await instrumented_generate(MockAIProvider(canned_response="ok"), "p")

    with patch.object(db_session, "commit", AsyncMock(side_effect=RuntimeError("db down"))):
        assert await persist_ai_calls(db_session, scope) is False
    assert scope.persisted is False


@pytest.mark.asyncio
async def test_prompts_and_secrets_never_reach_telemetry_rows_or_logs(db_session, caplog):
    leaky = NamedMock("anthropic", model_name="claude-opus-5-5", error=RuntimeError(f"echo {PROMPT_SECRET} {FAKE_KEY}"))
    ok = NamedMock("openai", model_name="gpt-4o-mini", canned_response=f"reply mentioning {PROMPT_SECRET}")

    with caplog.at_level(logging.INFO, logger="revora"):
        async with ai_call_scope(OP_REVIEW, organization_id=None) as scope:
            with pytest.raises(RuntimeError):
                await instrumented_generate(leaky, f"{PROMPT_SECRET} key={FAKE_KEY}", system_prompt=PROMPT_SECRET)
            await instrumented_generate(ok, PROMPT_SECRET)
        await persist_ai_calls(db_session, scope)

    assert "ai_call operation=review" in caplog.text
    assert PROMPT_SECRET not in caplog.text and FAKE_KEY not in caplog.text

    rows = (await db_session.execute(select(AICallEvent))).scalars().all()
    assert len(rows) == 2
    for row in rows:
        stored = " ".join(str(getattr(row, c.key)) for c in AICallEvent.__table__.columns)
        assert PROMPT_SECRET not in stored
        assert FAKE_KEY not in stored


# --------------------------------------------------------------------------------------------
# Review job integration
# --------------------------------------------------------------------------------------------

FINDING_JSON = json.dumps(
    {
        "findings": [
            {
                "category": "bug",
                "severity": "high",
                "file_path": "a.py",
                "line_start": 2,
                "line_end": 2,
                "title": "Suspicious assignment",
                "description": "d",
                "technical_evidence": "e",
                "potential_impact": "i",
                "suggested_remediation": "r",
                "confidence_score": 0.95,
            }
        ]
    }
)


def publisher_with_mock_ai(db_session) -> GitHubReviewPublisher:
    provider = MockAIProvider(canned_response=FINDING_JSON)
    router = FailoverProviderRouter(providers=[provider], priority_order=["mock"], allow_mock_fallback=False)
    return GitHubReviewPublisher(db_session, pipeline=ReviewPipeline(provider=provider, router=router))


async def _events(db_session):
    return (
        (await db_session.execute(select(AICallEvent).order_by(AICallEvent.created_at)))
        .scalars()
        .all()
    )


@pytest.mark.asyncio
async def test_review_job_records_calls_linked_to_org_review_job_and_attempt(db_session):
    job, review, repo, _ = await make_job(db_session)
    with GitHubMocks():
        result = await publisher_with_mock_ai(db_session).execute_review_job(job.id, worker_id="w1")

    assert result["status"] == "completed"
    [event] = await _events(db_session)
    assert (event.organization_id, event.review_id, event.repository_id) == (repo.organization_id, review.id, repo.id)
    assert (event.review_job_id, event.job_attempt, event.operation) == (job.id, 1, OP_REVIEW)
    assert (event.provider, event.model, event.outcome) == ("mock", "mock-v1", OUTCOME_SUCCESS)
    assert event.input_tokens and event.output_tokens
    assert event.pricing_status == "free"

    findings = (await db_session.execute(select(ReviewFinding).where(ReviewFinding.review_id == review.id))).scalars().all()
    assert findings and all((f.ai_provider, f.ai_model) == ("mock", "mock-v1") for f in findings)


@pytest.mark.asyncio
async def test_retry_reusing_snapshot_records_a_cache_hit_on_the_new_attempt(db_session):
    job, review, *_ = await make_job(db_session)
    with GitHubMocks():
        with patch.object(runner, "complete", AsyncMock(side_effect=RuntimeError("worker crashed"))):
            with pytest.raises(RuntimeError):
                await publisher_with_mock_ai(db_session).execute_review_job(job.id, worker_id="w1")
        result = await publisher_with_mock_ai(db_session).execute_review_job(job.id, worker_id="w2", ignore_backoff=True)

    assert result["status"] == "completed"
    first, second = await _events(db_session)
    assert (first.job_attempt, first.outcome) == (1, OUTCOME_SUCCESS)
    assert (second.job_attempt, second.outcome, second.cache_status) == (2, OUTCOME_CACHE_HIT, "review_snapshot")
    assert second.cost_usd == Decimal(0) and second.review_id == review.id


@pytest.mark.asyncio
async def test_failed_attempt_still_records_the_tokens_it_spent(db_session):
    job, *_ = await make_job(db_session)
    with GitHubMocks():
        with patch(
            "app.review_engine.pipeline.FindingValidator.validate_line_references",
            side_effect=RuntimeError("post-AI failure"),
        ):
            with pytest.raises(RuntimeError):
                await publisher_with_mock_ai(db_session).execute_review_job(job.id, worker_id="w1")

    assert (await reload_job(db_session, job.id)).status in ("queued", "failed")
    [event] = await _events(db_session)
    assert (event.outcome, event.job_attempt) == (OUTCOME_SUCCESS, 1)
    assert event.input_tokens


@pytest.mark.asyncio
async def test_usage_api_and_metrics_never_expose_prompts_or_secrets(client, db_session, auth_headers):
    """End to end (Issue #117): a failing provider whose error echoes the prompt and a key."""
    from app.models.organization import Organization
    from app.models.pull_request import PullRequest
    from app.models.repository import Repository
    from app.models.review import Review

    org_id = "test-org-id"  # conftest.auth_headers admin
    db_session.add_all(
        [
            Organization(id=org_id, name="Acme", slug="acme-redaction"),
            Repository(id="repo-r", organization_id=org_id, github_repo_id=9091, name="r", full_name="acme/r",
                       owner_login="acme"),
            PullRequest(id="pr-r", repository_id="repo-r", pr_number=1, title="t", author_login="a",
                        source_branch="f", target_branch="main", head_sha="h", base_sha="b"),
            Review(id="rev-r", repository_id="repo-r", pull_request_id="pr-r", commit_sha="h", status="failed"),
        ]
    )  # fmt: skip
    await db_session.commit()

    leaky = NamedMock("anthropic", model_name="claude-opus-5-5", error=RuntimeError(f"echo {PROMPT_SECRET} {FAKE_KEY}"))
    async with ai_call_scope(OP_REVIEW, organization_id=org_id, review_id="rev-r") as scope:
        with pytest.raises(RuntimeError):
            await instrumented_generate(leaky, f"{PROMPT_SECRET} key={FAKE_KEY}", system_prompt=PROMPT_SECRET)
    assert await persist_ai_calls(db_session, scope)

    responses = [
        await client.get("/api/v1/reviews/rev-r/ai-usage", headers=auth_headers),
        await client.get("/api/v1/ai-usage/summary", headers=auth_headers),
        await client.get("/api/v1/ai-usage/reviews", headers=auth_headers),
        await client.get("/api/v1/ai-usage/models", headers=auth_headers),
        await client.get("/metrics"),
    ]
    for resp in responses:
        assert resp.status_code == 200
        assert PROMPT_SECRET not in resp.text
        assert FAKE_KEY not in resp.text
        assert "card_number" not in resp.text
    assert responses[0].json()["calls"][0]["error_category"] == "other"
