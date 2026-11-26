"""AI provider call, cost, latency and budget metrics in Prometheus text format (Issue #117).

Like ``queue_metrics``, values are computed from the database at scrape time over a
rolling 24h window, because API and worker processes each make AI calls and restart
independently. Labels are limited to provider, model and outcome. No organization,
review or repository ids are emitted, and model cardinality is capped.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Dict, List, Tuple

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_call_event import AICallEvent
from app.review_engine.telemetry import OUTCOME_ERROR, OUTCOME_SUCCESS
from app.services.ai_budget_service import LEVEL_CRITICAL, LEVEL_WARNING, AIBudgetService
from app.services.ai_usage_service import utcnow

WINDOW = timedelta(hours=24)
MAX_MODEL_SERIES = 20
MAX_LATENCY_SAMPLES = 10_000
OTHER_MODEL = "other"
LATENCY_BUCKETS = (0.5, 1, 2, 5, 10, 20, 30, 60, 120)


def escape_label(value: str) -> str:
    """Escape a Prometheus label value (backslash, double quote, newline)."""
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


async def collect(session: AsyncSession) -> Dict[str, object]:
    start = utcnow() - WINDOW
    in_window = AICallEvent.created_at >= start

    grouped = (
        await session.execute(
            select(
                AICallEvent.provider,
                AICallEvent.model,
                AICallEvent.outcome,
                func.count(AICallEvent.id).label("n"),
                func.sum(AICallEvent.cost_usd).label("cost"),
            )
            .where(in_window)
            .group_by(AICallEvent.provider, AICallEvent.model, AICallEvent.outcome)
        )
    ).all()

    # Cap model cardinality: keep the busiest (provider, model) pairs, fold the rest into "other".
    volume: Dict[Tuple[str, str], int] = {}
    for r in grouped:
        volume[(r.provider, r.model)] = volume.get((r.provider, r.model), 0) + int(r.n)
    kept = {key for key, _ in sorted(volume.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_MODEL_SERIES]}

    calls: Dict[Tuple[str, str, str], int] = {}
    cost: Dict[Tuple[str, str], Decimal] = {}
    for r in grouped:
        model = r.model if (r.provider, r.model) in kept else OTHER_MODEL
        calls[(r.provider, model, r.outcome)] = calls.get((r.provider, model, r.outcome), 0) + int(r.n)
        if r.cost is not None:
            cost[(r.provider, model)] = cost.get((r.provider, model), Decimal(0)) + Decimal(str(r.cost))

    unpriced = (
        await session.execute(
            select(func.count(AICallEvent.id)).where(
                in_window, AICallEvent.outcome == OUTCOME_SUCCESS, AICallEvent.cost_usd.is_(None)
            )
        )
    ).scalar_one()
    fallback = (
        await session.execute(
            select(func.count(AICallEvent.id)).where(
                in_window, and_(AICallEvent.outcome == OUTCOME_SUCCESS, AICallEvent.is_fallback.is_(True))
            )
        )
    ).scalar_one()

    latency_rows = (
        await session.execute(
            select(AICallEvent.provider, AICallEvent.latency_ms)
            .where(in_window, AICallEvent.outcome.in_((OUTCOME_SUCCESS, OUTCOME_ERROR)))
            .order_by(AICallEvent.created_at.desc())
            .limit(MAX_LATENCY_SAMPLES)
        )
    ).all()
    latencies: Dict[str, List[float]] = {}
    for provider, ms in latency_rows:
        latencies.setdefault(provider, []).append(int(ms) / 1000)

    budget_levels = await AIBudgetService(session).level_counts()

    return {
        "calls": calls,
        "cost": cost,
        "unpriced": int(unpriced or 0),
        "fallback": int(fallback or 0),
        "latencies": latencies,
        "budget_levels": budget_levels,
    }


def render(data: Dict[str, object]) -> str:
    calls: Dict[Tuple[str, str, str], int] = data["calls"]  # type: ignore[assignment]
    cost: Dict[Tuple[str, str], Decimal] = data["cost"]  # type: ignore[assignment]
    latencies: Dict[str, List[float]] = data["latencies"]  # type: ignore[assignment]
    budget_levels: Dict[str, int] = data["budget_levels"]  # type: ignore[assignment]
    e = escape_label

    lines: List[str] = [
        "# HELP revora_ai_calls_24h AI provider calls in the last 24h by provider, model and outcome.",
        "# TYPE revora_ai_calls_24h gauge",
    ]
    for (provider, model, outcome), n in sorted(calls.items()):
        lines.append(f'revora_ai_calls_24h{{provider="{e(provider)}",model="{e(model)}",outcome="{e(outcome)}"}} {n}')

    lines += [
        "# HELP revora_ai_cost_usd_24h Estimated AI spend (USD, list prices) in the last 24h; excludes unpriced calls.",
        "# TYPE revora_ai_cost_usd_24h gauge",
    ]
    for (provider, model), usd in sorted(cost.items()):
        lines.append(f'revora_ai_cost_usd_24h{{provider="{e(provider)}",model="{e(model)}"}} {float(usd):.6f}')

    lines += [
        "# HELP revora_ai_unpriced_calls_24h Successful AI calls in the last 24h whose cost could not be estimated.",
        "# TYPE revora_ai_unpriced_calls_24h gauge",
        f"revora_ai_unpriced_calls_24h {data['unpriced']}",
        "# HELP revora_ai_fallback_calls_24h Successful AI calls in the last 24h served by a fallback provider.",
        "# TYPE revora_ai_fallback_calls_24h gauge",
        f"revora_ai_fallback_calls_24h {data['fallback']}",
        "# HELP revora_ai_call_latency_seconds Latency of AI provider calls in the last 24h.",
        "# TYPE revora_ai_call_latency_seconds histogram",
    ]
    for provider in sorted(latencies):
        samples = latencies[provider]
        label = f'provider="{e(provider)}"'
        for bound in LATENCY_BUCKETS:
            count = sum(1 for s in samples if s <= bound)
            lines.append(f'revora_ai_call_latency_seconds_bucket{{{label},le="{bound}"}} {count}')
        lines.append(f'revora_ai_call_latency_seconds_bucket{{{label},le="+Inf"}} {len(samples)}')
        lines.append(f"revora_ai_call_latency_seconds_sum{{{label}}} {sum(samples):.3f}")
        lines.append(f"revora_ai_call_latency_seconds_count{{{label}}} {len(samples)}")

    lines += [
        "# HELP revora_ai_budget_orgs Organizations with an enabled AI budget, by current month utilization level.",
        "# TYPE revora_ai_budget_orgs gauge",
    ]
    for level in ("ok", LEVEL_WARNING, LEVEL_CRITICAL):
        lines.append(f'revora_ai_budget_orgs{{level="{level}"}} {budget_levels.get(level, 0)}')
    return "\n".join(lines) + "\n"
