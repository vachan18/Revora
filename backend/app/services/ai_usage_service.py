"""AI usage queries: cost, latency and quality per organization and per review (Issue #117).

Every query is tenant-scoped by ``organization_id`` and bounded by a time window, and
reads only aggregated or categorised columns of ``ai_call_events``.

Definitions used throughout:

* ``calls`` are real provider attempts (outcome ``success`` or ``error``). Providers the
  failover router skipped and reused (cached) results are counted separately.
* ``cost_usd`` is the sum of priced calls, or ``None`` when no call in the group was
  priced. ``unpriced_calls`` counts successful calls whose cost could not be estimated
  (unknown model, or the provider reported no usage), so missing spend is visible.
* ``error_rate`` is failed / calls. ``fallback_rate`` is the share of successful calls
  served by a fallback provider rather than the first one in the chain.
* Latency percentiles use the most recent ``MAX_LATENCY_SAMPLES`` calls, computed in
  Python so they behave the same on PostgreSQL and SQLite.
"""

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_benchmark_run import AIBenchmarkRun
from app.models.ai_call_event import AICallEvent
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.review_engine.telemetry import (
    OP_REVIEW,
    OUTCOME_CACHE_HIT,
    OUTCOME_ERROR,
    OUTCOME_SUCCESS,
)
from app.schemas.ai_usage import (
    AIBenchmarkSummary,
    AICallEventRead,
    AIModelQuality,
    AIModelQualityReport,
    AIModelUsage,
    AIOperationUsage,
    AIReviewCost,
    AIUsageDailyPoint,
    AIUsageSummary,
    AIUsageTotals,
    ReviewAIUsage,
)

DEFAULT_WINDOW_DAYS = 30
MAX_WINDOW_DAYS = 90
MAX_LATENCY_SAMPLES = 10_000
MAX_REVIEW_CALL_ROWS = 500
MAX_TOP_REVIEWS = 50

_ATTEMPTED = (OUTCOME_SUCCESS, OUTCOME_ERROR)
_USD_QUANT = Decimal("0.000001")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_usd(value: Any) -> Optional[float]:
    """Round a DB numeric (Decimal, float or None) to a float USD amount."""
    if value is None:
        return None
    return float(Decimal(str(value)).quantize(_USD_QUANT))


def percentile(values: Sequence[int], pct: float) -> Optional[int]:
    """Nearest-rank percentile; None for an empty sample."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(math.ceil(pct / 100 * len(ordered)) - 1, 0)
    return int(ordered[rank])


def _rate(numerator: int, denominator: int) -> Optional[float]:
    return round(numerator / denominator, 4) if denominator else None


@dataclass
class _Usage:
    """Running totals over grouped ``ai_call_events`` rows."""

    calls: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0
    cache_hits: int = 0
    fallback_successes: int = 0
    unpriced: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: Decimal = field(default_factory=lambda: Decimal(0))
    priced_rows: int = 0
    attempted_latency_ms: int = 0

    def add(self, row: Any) -> None:
        count = int(row.n or 0)
        if row.outcome == OUTCOME_SUCCESS:
            self.calls += count
            self.successful += count
            if row.is_fallback:
                self.fallback_successes += count
        elif row.outcome == OUTCOME_ERROR:
            self.calls += count
            self.failed += count
        elif row.outcome == OUTCOME_CACHE_HIT:
            self.cache_hits += count
        else:
            self.skipped += count
        if row.outcome in _ATTEMPTED:
            self.attempted_latency_ms += int(row.latency or 0)
        self.unpriced += int(row.unpriced or 0)
        self.input_tokens += int(row.tokens_in or 0)
        self.output_tokens += int(row.tokens_out or 0)
        self.priced_rows += int(row.priced or 0)
        if row.cost is not None:
            self.cost += Decimal(str(row.cost))

    @property
    def cost_usd(self) -> Optional[float]:
        return to_usd(self.cost) if self.priced_rows else None

    def totals(self, latencies: Sequence[int]) -> AIUsageTotals:
        return AIUsageTotals(
            calls=self.calls,
            successful_calls=self.successful,
            failed_calls=self.failed,
            skipped_calls=self.skipped,
            cache_hits=self.cache_hits,
            fallback_calls=self.fallback_successes,
            unpriced_calls=self.unpriced,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            cost_usd=self.cost_usd,
            error_rate=_rate(self.failed, self.calls),
            fallback_rate=_rate(self.fallback_successes, self.successful),
            avg_latency_ms=int(self.attempted_latency_ms / self.calls) if self.calls else None,
            p50_latency_ms=percentile(latencies, 50),
            p95_latency_ms=percentile(latencies, 95),
        )


def _aggregate_columns() -> List[Any]:
    unpriced = case(
        (and_(AICallEvent.outcome == OUTCOME_SUCCESS, AICallEvent.cost_usd.is_(None)), 1),
        else_=0,
    )
    return [
        func.count(AICallEvent.id).label("n"),
        func.sum(AICallEvent.input_tokens).label("tokens_in"),
        func.sum(AICallEvent.output_tokens).label("tokens_out"),
        func.sum(AICallEvent.cost_usd).label("cost"),
        func.count(AICallEvent.cost_usd).label("priced"),
        func.sum(AICallEvent.latency_ms).label("latency"),
        func.sum(unpriced).label("unpriced"),
    ]


def _as_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


class AIUsageService:
    def __init__(self, session: AsyncSession):
        self.session = session

    # ── internal helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def window(days: int, now: Optional[datetime] = None) -> Tuple[datetime, datetime]:
        days = min(max(int(days), 1), MAX_WINDOW_DAYS)
        end = now or utcnow()
        return end - timedelta(days=days), end

    async def _grouped(self, *filters: Any) -> List[Any]:
        stmt = (
            select(
                AICallEvent.provider,
                AICallEvent.model,
                AICallEvent.operation,
                AICallEvent.outcome,
                AICallEvent.is_fallback,
                *_aggregate_columns(),
            )
            .where(*filters)
            .group_by(
                AICallEvent.provider,
                AICallEvent.model,
                AICallEvent.operation,
                AICallEvent.outcome,
                AICallEvent.is_fallback,
            )
        )
        return list((await self.session.execute(stmt)).all())

    async def _latency_samples(self, *filters: Any) -> List[Tuple[str, str, int]]:
        stmt = (
            select(AICallEvent.provider, AICallEvent.model, AICallEvent.latency_ms)
            .where(*filters, AICallEvent.outcome.in_(_ATTEMPTED))
            .order_by(AICallEvent.created_at.desc())
            .limit(MAX_LATENCY_SAMPLES)
        )
        return [(r.provider, r.model, int(r.latency_ms)) for r in (await self.session.execute(stmt)).all()]

    @staticmethod
    def _fold(rows: Iterable[Any]) -> _Usage:
        usage = _Usage()
        for row in rows:
            usage.add(row)
        return usage

    # ── organization ────────────────────────────────────────────────────────────────

    async def org_summary(self, organization_id: str, days: int = DEFAULT_WINDOW_DAYS) -> AIUsageSummary:
        start, end = self.window(days)
        filters = (AICallEvent.organization_id == organization_id, AICallEvent.created_at >= start)

        rows = await self._grouped(*filters)
        samples = await self._latency_samples(*filters)

        by_model: Dict[Tuple[str, str], _Usage] = {}
        by_operation: Dict[str, _Usage] = {}
        for row in rows:
            by_model.setdefault((row.provider, row.model), _Usage()).add(row)
            by_operation.setdefault(row.operation, _Usage()).add(row)

        model_latencies: Dict[Tuple[str, str], List[int]] = {}
        for provider, model, latency in samples:
            model_latencies.setdefault((provider, model), []).append(latency)

        model_usage = [
            AIModelUsage(
                provider=provider,
                model=model,
                calls=u.calls,
                failed_calls=u.failed,
                fallback_calls=u.fallback_successes,
                unpriced_calls=u.unpriced,
                input_tokens=u.input_tokens,
                output_tokens=u.output_tokens,
                cost_usd=u.cost_usd,
                error_rate=_rate(u.failed, u.calls),
                p95_latency_ms=percentile(model_latencies.get((provider, model), []), 95),
            )
            for (provider, model), u in by_model.items()
        ]
        model_usage.sort(key=lambda m: (-(m.cost_usd or 0), -m.calls, m.provider, m.model))

        operation_usage = [
            AIOperationUsage(operation=op, calls=u.calls, cost_usd=u.cost_usd) for op, u in by_operation.items()
        ]
        operation_usage.sort(key=lambda o: (-(o.cost_usd or 0), -o.calls, o.operation))

        day = func.date(AICallEvent.created_at)
        daily_rows = (
            await self.session.execute(
                select(
                    day.label("day"),
                    func.sum(case((AICallEvent.outcome.in_(_ATTEMPTED), 1), else_=0)).label("calls"),
                    func.sum(AICallEvent.cost_usd).label("cost"),
                    func.count(AICallEvent.cost_usd).label("priced"),
                )
                .where(*filters)
                .group_by(day)
                .order_by(day)
            )
        ).all()
        daily = [
            AIUsageDailyPoint(
                date=_as_date(r.day),
                calls=int(r.calls or 0),
                cost_usd=to_usd(r.cost) if int(r.priced or 0) else None,
            )
            for r in daily_rows
        ]

        return AIUsageSummary(
            window_days=(end - start).days,
            window_start=start,
            window_end=end,
            totals=self._fold(rows).totals([s[2] for s in samples]),
            by_model=model_usage,
            by_operation=operation_usage,
            daily=daily,
        )

    async def top_reviews_by_cost(
        self, organization_id: str, days: int = DEFAULT_WINDOW_DAYS, limit: int = 10
    ) -> List[AIReviewCost]:
        start, _ = self.window(days)
        limit = min(max(int(limit), 1), MAX_TOP_REVIEWS)
        attempted = case((AICallEvent.outcome.in_(_ATTEMPTED), 1), else_=0)
        failed = case((AICallEvent.outcome == OUTCOME_ERROR, 1), else_=0)
        fallback = case((and_(AICallEvent.outcome == OUTCOME_SUCCESS, AICallEvent.is_fallback.is_(True)), 1), else_=0)
        unpriced = case((and_(AICallEvent.outcome == OUTCOME_SUCCESS, AICallEvent.cost_usd.is_(None)), 1), else_=0)
        cost = func.sum(AICallEvent.cost_usd)
        latency = func.sum(AICallEvent.latency_ms)

        rows = (
            await self.session.execute(
                select(
                    AICallEvent.review_id,
                    func.min(AICallEvent.created_at).label("first_call_at"),
                    func.sum(attempted).label("calls"),
                    func.sum(failed).label("failed"),
                    func.sum(fallback).label("fallback"),
                    func.sum(unpriced).label("unpriced"),
                    cost.label("cost"),
                    func.count(AICallEvent.cost_usd).label("priced"),
                    latency.label("latency"),
                )
                .where(
                    AICallEvent.organization_id == organization_id,
                    AICallEvent.created_at >= start,
                    AICallEvent.review_id.is_not(None),
                )
                .group_by(AICallEvent.review_id)
                .order_by(func.coalesce(cost, 0).desc(), func.coalesce(latency, 0).desc())
                .limit(limit)
            )
        ).all()
        if not rows:
            return []

        review_ids = [r.review_id for r in rows]
        context = {
            r.review_id: r
            for r in (
                await self.session.execute(
                    select(
                        Review.id.label("review_id"),
                        PullRequest.id.label("pull_request_id"),
                        PullRequest.pr_number,
                        PullRequest.title,
                        Repository.id.label("repository_id"),
                        Repository.full_name,
                    )
                    .join(PullRequest, PullRequest.id == Review.pull_request_id)
                    .join(Repository, Repository.id == Review.repository_id)
                    .where(Review.id.in_(review_ids), Repository.organization_id == organization_id)
                )
            ).all()
        }

        result: List[AIReviewCost] = []
        for r in rows:
            ctx = context.get(r.review_id)
            result.append(
                AIReviewCost(
                    review_id=r.review_id,
                    pull_request_id=ctx.pull_request_id if ctx else None,
                    pr_number=ctx.pr_number if ctx else None,
                    pr_title=ctx.title if ctx else None,
                    repository_id=ctx.repository_id if ctx else None,
                    repository_name=ctx.full_name if ctx else None,
                    first_call_at=r.first_call_at,
                    calls=int(r.calls or 0),
                    failed_calls=int(r.failed or 0),
                    fallback_calls=int(r.fallback or 0),
                    unpriced_calls=int(r.unpriced or 0),
                    cost_usd=to_usd(r.cost) if int(r.priced or 0) else None,
                    total_latency_ms=int(r.latency or 0),
                )
            )
        return result

    # ── review ──────────────────────────────────────────────────────────────────────

    async def review_usage(self, review_id: str, organization_id: Optional[str]) -> ReviewAIUsage:
        """All AI calls recorded for one review (every job attempt, re-review excluded)."""
        filters: List[Any] = [AICallEvent.review_id == review_id]
        if organization_id:
            filters.append(AICallEvent.organization_id == organization_id)

        rows = await self._grouped(*filters)
        samples = await self._latency_samples(*filters)
        events = (
            (
                await self.session.execute(
                    select(AICallEvent)
                    .where(*filters)
                    .order_by(AICallEvent.created_at.asc(), AICallEvent.id.asc())
                    .limit(MAX_REVIEW_CALL_ROWS + 1)
                )
            )
            .scalars()
            .all()
        )
        truncated = len(events) > MAX_REVIEW_CALL_ROWS
        calls = [
            AICallEventRead.model_validate(e).model_copy(update={"cost_usd": to_usd(e.cost_usd)})
            for e in events[:MAX_REVIEW_CALL_ROWS]
        ]
        return ReviewAIUsage(
            review_id=review_id,
            totals=self._fold(rows).totals([s[2] for s in samples]),
            calls=calls,
            truncated=truncated,
        )

    # ── quality ─────────────────────────────────────────────────────────────────────

    async def model_quality(self, organization_id: str, days: int = DEFAULT_WINDOW_DAYS) -> AIModelQualityReport:
        """Per provider/model: production finding triage, review cost/latency and latest benchmark."""
        start, end = self.window(days)

        confirmed = case((ReviewFinding.finding_status == "confirmed", 1), else_=0)
        dismissed = case((ReviewFinding.finding_status == "dismissed_false_positive", 1), else_=0)
        finding_rows = (
            await self.session.execute(
                select(
                    ReviewFinding.ai_provider,
                    ReviewFinding.ai_model,
                    func.count(ReviewFinding.id).label("findings"),
                    func.sum(confirmed).label("confirmed"),
                    func.sum(dismissed).label("dismissed"),
                )
                .join(Repository, Repository.id == ReviewFinding.repository_id)
                .where(
                    Repository.organization_id == organization_id,
                    ReviewFinding.created_at >= start,
                    ReviewFinding.ai_model.is_not(None),
                )
                .group_by(ReviewFinding.ai_provider, ReviewFinding.ai_model)
            )
        ).all()

        call_filters = (
            AICallEvent.organization_id == organization_id,
            AICallEvent.created_at >= start,
            AICallEvent.operation == OP_REVIEW,
        )
        call_rows = (
            await self.session.execute(
                select(
                    AICallEvent.provider,
                    AICallEvent.model,
                    func.count(AICallEvent.id).label("calls"),
                    func.count(func.distinct(AICallEvent.review_id)).label("reviews"),
                    func.sum(AICallEvent.cost_usd).label("cost"),
                    func.count(AICallEvent.cost_usd).label("priced"),
                )
                .where(*call_filters, AICallEvent.outcome.in_(_ATTEMPTED))
                .group_by(AICallEvent.provider, AICallEvent.model)
            )
        ).all()
        latencies: Dict[Tuple[str, str], List[int]] = {}
        for provider, model, latency in await self._latency_samples(*call_filters):
            latencies.setdefault((provider, model), []).append(latency)

        models: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for r in finding_rows:
            key = (r.ai_provider or "unknown", r.ai_model)
            models.setdefault(key, {}).update(
                findings=int(r.findings or 0), confirmed=int(r.confirmed or 0), dismissed=int(r.dismissed or 0)
            )
        for r in call_rows:
            models.setdefault((r.provider, r.model), {}).update(
                calls=int(r.calls or 0),
                reviews=int(r.reviews or 0),
                cost=r.cost if int(r.priced or 0) else None,
            )

        benchmarks = await self._latest_benchmarks(models.keys())

        report: List[AIModelQuality] = []
        for (provider, model), data in models.items():
            conf, dism = data.get("confirmed", 0), data.get("dismissed", 0)
            reviews = data.get("reviews", 0)
            cost = data.get("cost")
            report.append(
                AIModelQuality(
                    provider=provider,
                    model=model,
                    findings=data.get("findings", 0),
                    confirmed_findings=conf,
                    dismissed_false_positives=dism,
                    false_positive_rate=_rate(dism, conf + dism),
                    accuracy=_rate(conf, conf + dism),
                    review_calls=data.get("calls", 0),
                    reviews=reviews,
                    cost_usd=to_usd(cost),
                    avg_cost_per_review_usd=to_usd(Decimal(str(cost)) / reviews)
                    if cost is not None and reviews
                    else None,
                    p95_latency_ms=percentile(latencies.get((provider, model), []), 95),
                    benchmark=benchmarks.get((provider, model)),
                )
            )
        report.sort(key=lambda m: (-m.review_calls, -m.findings, m.provider, m.model))
        return AIModelQualityReport(window_days=(end - start).days, models=report)

    async def _latest_benchmarks(self, keys: Iterable[Tuple[str, str]]) -> Dict[Tuple[str, str], AIBenchmarkSummary]:
        wanted = set(keys)
        if not wanted:
            return {}
        rows = (
            (
                await self.session.execute(
                    select(AIBenchmarkRun)
                    .where(AIBenchmarkRun.model.in_({model for _, model in wanted}))
                    .order_by(AIBenchmarkRun.created_at.desc())
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )
        latest: Dict[Tuple[str, str], AIBenchmarkSummary] = {}
        for run in rows:
            key = (run.provider, run.model)
            if key in wanted and key not in latest:
                latest[key] = AIBenchmarkSummary(
                    run_id=run.id,
                    created_at=run.created_at,
                    dataset_version=run.dataset_version,
                    mode=run.mode,
                    case_count=run.case_count,
                    precision=run.precision,
                    recall=run.recall,
                    f1_score=run.f1_score,
                    false_positive_rate=run.false_positive_rate,
                    passed_gates=run.passed_gates,
                )
        return latest
