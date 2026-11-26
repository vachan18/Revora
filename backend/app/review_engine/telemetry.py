"""Per-call AI provider telemetry: provider, model, tokens, cost, latency, outcome (Issue #117).

How it fits together:

* Entry points that own a DB session (review jobs, fix proposals, test suggestions,
  provider tests, benchmark runs) open ``ai_call_scope(...)`` with the review /
  organization / job identifiers they already hold. A ContextVar carries the scope
  down to the provider layer, including into ``asyncio.gather`` tasks, without
  threading IDs through every signature.
* Every provider call goes through ``instrumented_generate``, which times the call,
  prices it and appends an ``AICallRecord`` to the active scope. With no scope the
  record is only logged.
* The failover router marks each attempt with ``failover_attempt(...)`` and records
  providers it skipped, so fallback and circuit-breaker behaviour is visible.
* The owner of the scope calls ``persist_ai_calls(session, scope)`` at a point where
  its session holds no other pending work.

Records have no free-text fields. Prompts, responses and provider error messages are
never stored or logged here; errors are reduced to a category and HTTP status.
"""

import asyncio
import contextlib
import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import AsyncIterator, Iterator, List, Optional, Tuple

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.review_engine.pricing import PRICING_STATUS_FREE, PRICING_VERSION, estimate_cost
from app.review_engine.providers.base import PROVIDER_HTTP_ERROR_CODE, BaseAIProvider

# Operations (what the AI call was for).
OP_REVIEW = "review"
OP_FIX_SUGGESTION = "fix_suggestion"
OP_TEST_GENERATION = "test_generation"
OP_HEALTH_CHECK = "health_check"
OP_BENCHMARK = "benchmark"
OP_ANALYZE_DIFF = "analyze_diff"
OP_MCP = "mcp"
OP_UNSCOPED = "unscoped"

# Outcomes.
OUTCOME_SUCCESS = "success"
OUTCOME_ERROR = "error"
OUTCOME_SKIPPED_CIRCUIT_OPEN = "skipped_circuit_open"
OUTCOME_SKIPPED_UNCONFIGURED = "skipped_unconfigured"
OUTCOME_CACHE_HIT = "cache_hit"

# Error categories (derived from exception type and HTTP status, never the message).
ERR_TIMEOUT = "timeout"
ERR_RATE_LIMITED = "rate_limited"
ERR_AUTH = "auth"
ERR_CLIENT = "client_error"
ERR_SERVER = "server_error"
ERR_CONNECTION = "connection"
ERR_PROVIDER = "provider_error"
ERR_OTHER = "other"


@dataclass(frozen=True)
class AICallContext:
    operation: str = OP_UNSCOPED
    organization_id: Optional[str] = None
    review_id: Optional[str] = None
    repository_id: Optional[str] = None
    review_job_id: Optional[str] = None
    job_attempt: Optional[int] = None
    benchmark_run_id: Optional[str] = None


@dataclass
class AICallRecord:
    context: AICallContext
    provider: str
    model: str
    outcome: str
    latency_ms: int = 0
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_usd: Optional[Decimal] = None
    pricing_status: str = PRICING_STATUS_FREE
    pricing_version: str = PRICING_VERSION
    error_category: Optional[str] = None
    http_status: Optional[int] = None
    cache_status: Optional[str] = None
    failover_chain_id: Optional[str] = None
    failover_position: Optional[int] = None
    is_fallback: bool = False
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class AICallScope:
    context: AICallContext
    records: List[AICallRecord] = field(default_factory=list)
    persisted: bool = False

    def totals(self) -> Tuple[int, int, Optional[Decimal], int]:
        """(input tokens, output tokens, priced cost or None if nothing priced, latency ms)."""
        tokens_in = sum(r.input_tokens or 0 for r in self.records)
        tokens_out = sum(r.output_tokens or 0 for r in self.records)
        costs = [r.cost_usd for r in self.records if r.cost_usd is not None]
        latency = sum(r.latency_ms for r in self.records)
        return tokens_in, tokens_out, (sum(costs, Decimal(0)) if costs else None), latency


@dataclass(frozen=True)
class FailoverAttempt:
    chain_id: str
    position: int
    is_fallback: bool


_current_scope: ContextVar[Optional[AICallScope]] = ContextVar("ai_call_scope", default=None)
_current_attempt: ContextVar[Optional[FailoverAttempt]] = ContextVar("ai_failover_attempt", default=None)


def current_scope() -> Optional[AICallScope]:
    return _current_scope.get()


@contextlib.asynccontextmanager
async def ai_call_scope(operation: str, **ids: Optional[object]) -> AsyncIterator[AICallScope]:
    """Collect telemetry for AI calls made inside this block."""
    context = AICallContext(operation=operation, **ids)  # type: ignore[arg-type]
    scope = AICallScope(context=context)
    token = _current_scope.set(scope)
    try:
        yield scope
    finally:
        _current_scope.reset(token)


@contextlib.contextmanager
def failover_attempt(chain_id: str, position: int, is_fallback: bool) -> Iterator[None]:
    token = _current_attempt.set(FailoverAttempt(chain_id, position, is_fallback))
    try:
        yield
    finally:
        _current_attempt.reset(token)


def classify_error(exc: BaseException) -> Tuple[str, Optional[int]]:
    """Map an exception to (error category, HTTP status) without reading its message."""
    if isinstance(exc, (httpx.TimeoutException, asyncio.TimeoutError, TimeoutError)):
        return ERR_TIMEOUT, None
    if isinstance(exc, httpx.RequestError):
        return ERR_CONNECTION, None
    if isinstance(exc, RevoraException):
        if exc.code != PROVIDER_HTTP_ERROR_CODE:
            return ERR_PROVIDER, None
        status = exc.status_code
        if status == 429:
            return ERR_RATE_LIMITED, status
        if status in (401, 403):
            return ERR_AUTH, status
        if status >= 500:
            return ERR_SERVER, status
        return ERR_CLIENT, status
    return ERR_OTHER, None


def _record(record: AICallRecord) -> None:
    scope = _current_scope.get()
    if scope is not None:
        scope.records.append(record)
    ctx = record.context
    logger.info(
        "ai_call operation=%s provider=%s model=%s outcome=%s error_category=%s http_status=%s "
        "input_tokens=%s output_tokens=%s cost_usd=%s pricing=%s latency_ms=%s fallback=%s "
        "review_id=%s organization_id=%s job_attempt=%s",
        ctx.operation,
        record.provider,
        record.model,
        record.outcome,
        record.error_category,
        record.http_status,
        record.input_tokens,
        record.output_tokens,
        record.cost_usd,
        record.pricing_status,
        record.latency_ms,
        record.is_fallback,
        ctx.review_id,
        ctx.organization_id,
        ctx.job_attempt,
    )


def _context() -> AICallContext:
    scope = _current_scope.get()
    return scope.context if scope is not None else AICallContext()


def _attempt_fields() -> dict:
    attempt = _current_attempt.get()
    if attempt is None:
        return {}
    return {
        "failover_chain_id": attempt.chain_id,
        "failover_position": attempt.position,
        "is_fallback": attempt.is_fallback,
    }


async def instrumented_generate(
    provider: BaseAIProvider,
    prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.2,
) -> str:
    """Call ``provider.generate`` and record provider, model, usage, cost, latency and outcome."""
    start = time.perf_counter()
    try:
        completion = await provider.generate(
            prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
        )
    except BaseException as exc:
        category, status = classify_error(exc)
        _record(
            AICallRecord(
                context=_context(),
                provider=provider.provider_name,
                model=provider.model_name,
                outcome=OUTCOME_ERROR,
                latency_ms=int((time.perf_counter() - start) * 1000),
                pricing_status=estimate_cost(provider.provider_name, provider.model_name, None, None)[1],
                error_category=category,
                http_status=status,
                **_attempt_fields(),
            )
        )
        raise

    cost, pricing_status = estimate_cost(
        provider.provider_name, provider.model_name, completion.input_tokens, completion.output_tokens
    )
    _record(
        AICallRecord(
            context=_context(),
            provider=provider.provider_name,
            model=provider.model_name,
            outcome=OUTCOME_SUCCESS,
            latency_ms=int((time.perf_counter() - start) * 1000),
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            cost_usd=cost,
            pricing_status=pricing_status,
            **_attempt_fields(),
        )
    )
    return completion.text


def record_skipped_provider(
    provider_name: str,
    model_name: Optional[str],
    outcome: str,
    chain_id: str,
    position: int,
) -> None:
    """Record a provider the failover router skipped (open circuit or not configured)."""
    _record(
        AICallRecord(
            context=_context(),
            provider=provider_name,
            model=model_name or "unknown",
            outcome=outcome,
            pricing_status=PRICING_STATUS_FREE,
            failover_chain_id=chain_id,
            failover_position=position,
            is_fallback=position > 0,
        )
    )


def record_cache_hit(provider_name: str, model_name: str, cache_status: str) -> None:
    """Record AI work that was reused instead of re-run (no provider call, no cost)."""
    _record(
        AICallRecord(
            context=_context(),
            provider=provider_name,
            model=model_name,
            outcome=OUTCOME_CACHE_HIT,
            cost_usd=Decimal(0),
            pricing_status=PRICING_STATUS_FREE,
            cache_status=cache_status,
        )
    )


async def persist_ai_calls(session: AsyncSession, scope: Optional[AICallScope]) -> bool:
    """Write a scope's records and commit. Never raises: telemetry must not fail the caller.

    Call only where ``session`` has no other pending work, so this commit cannot
    publish (or a failure here roll back) anything else. Idempotent per scope.
    """
    if scope is None or scope.persisted or not scope.records:
        return False
    from app.models.ai_call_event import AICallEvent

    try:
        for r in scope.records:
            ctx = r.context
            session.add(
                AICallEvent(
                    id=r.id,
                    created_at=r.created_at,
                    organization_id=ctx.organization_id,
                    review_id=ctx.review_id,
                    repository_id=ctx.repository_id,
                    review_job_id=ctx.review_job_id,
                    job_attempt=ctx.job_attempt,
                    benchmark_run_id=ctx.benchmark_run_id,
                    operation=ctx.operation,
                    provider=r.provider[:50],
                    model=r.model[:100],
                    failover_chain_id=r.failover_chain_id,
                    failover_position=r.failover_position,
                    is_fallback=r.is_fallback,
                    outcome=r.outcome,
                    error_category=r.error_category,
                    http_status=r.http_status,
                    cache_status=r.cache_status,
                    input_tokens=r.input_tokens,
                    output_tokens=r.output_tokens,
                    cost_usd=r.cost_usd,
                    pricing_status=r.pricing_status,
                    pricing_version=r.pricing_version,
                    latency_ms=r.latency_ms,
                )
            )
        await session.commit()
        scope.persisted = True
    except Exception as exc:
        logger.error("ai_call_persist_failed error_type=%s records=%s", type(exc).__name__, len(scope.records))
        with contextlib.suppress(Exception):
            await session.rollback()
        return False

    # New spend may have crossed an organization's budget threshold. Alert-only and
    # never raises: a budget problem must not fail the review that spent the money.
    spending_orgs = {
        r.context.organization_id for r in scope.records if r.context.organization_id and r.cost_usd
    }
    if spending_orgs:
        try:
            from app.services.ai_budget_service import check_budgets_after_persist

            await check_budgets_after_persist(session, spending_orgs)
        except Exception as exc:
            logger.error("ai_budget_check_failed error_type=%s", type(exc).__name__)
    return True
