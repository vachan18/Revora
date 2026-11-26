"""AI provider metrics on /metrics (Issue #117)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_call_event import AICallEvent
from app.models.organization import Organization
from app.models.organization_ai_budget import OrganizationAIBudget
from app.services import ai_metrics


def _event(
    *,
    provider: str = "anthropic",
    model: str = "claude-sonnet-4-5",
    outcome: str = "success",
    cost: Optional[str] = "0.5",
    latency: int = 1500,
    fallback: bool = False,
    org: Optional[str] = "org-secret-id",
    age: timedelta = timedelta(minutes=5),
) -> AICallEvent:
    return AICallEvent(
        created_at=datetime.now(timezone.utc) - age,
        organization_id=org,
        review_id=None,
        operation="review",
        provider=provider,
        model=model,
        outcome=outcome,
        is_fallback=fallback,
        cost_usd=Decimal(cost) if cost is not None else None,
        pricing_status="priced" if cost is not None else "unpriced",
        latency_ms=latency,
    )


@pytest.fixture
async def seeded(db_session: AsyncSession):
    db_session.add_all(
        [
            Organization(id="org-secret-id", name="Org", slug="org-secret"),
            Organization(id="org-two", name="Org 2", slug="org-two"),
            OrganizationAIBudget(organization_id="org-secret-id", monthly_budget_usd=Decimal("1.00")),
            OrganizationAIBudget(organization_id="org-two", monthly_budget_usd=Decimal("100.00")),
            _event(),
            _event(outcome="error", cost=None, latency=300),
            _event(provider="openai", model="gpt-5", cost="0.25", fallback=True, latency=4000),
            _event(model="mystery", cost=None),
            _event(outcome="skipped_circuit_open", cost=None, latency=0),
            # Outside the 24h window (no org, so it does not affect month-to-date budgets).
            _event(cost="99", age=timedelta(hours=30), org=None),
        ]
    )
    await db_session.commit()


@pytest.mark.asyncio
async def test_metrics_expose_ai_calls_cost_latency_and_budget_levels(client: AsyncClient, seeded):
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    body = resp.text

    assert 'revora_ai_calls_24h{provider="anthropic",model="claude-sonnet-4-5",outcome="success"} 1' in body
    assert 'revora_ai_calls_24h{provider="anthropic",model="claude-sonnet-4-5",outcome="error"} 1' in body
    assert 'outcome="skipped_circuit_open"} 1' in body
    assert 'revora_ai_cost_usd_24h{provider="anthropic",model="claude-sonnet-4-5"} 0.500000' in body
    assert 'revora_ai_cost_usd_24h{provider="openai",model="gpt-5"} 0.250000' in body
    assert "revora_ai_unpriced_calls_24h 1" in body
    assert "revora_ai_fallback_calls_24h 1" in body
    # Only real attempts are timed: 3 anthropic (success, error, mystery) and 1 openai.
    assert 'revora_ai_call_latency_seconds_count{provider="anthropic"} 3' in body
    assert 'revora_ai_call_latency_seconds_bucket{provider="openai",le="2"} 0' in body
    assert 'revora_ai_call_latency_seconds_bucket{provider="openai",le="5"} 1' in body
    # $0.50 of a $1 budget is ok (below 80%); the second org spent nothing.
    assert 'revora_ai_budget_orgs{level="ok"} 2' in body
    assert 'revora_ai_budget_orgs{level="critical"} 0' in body
    # The 30h-old $99 call is outside the window.
    assert "99.000000" not in body
    # Queue metrics are still served alongside.
    assert "revora_review_queue_depth" in body


@pytest.mark.asyncio
async def test_metrics_never_carry_tenant_identifiers(client: AsyncClient, seeded):
    body = (await client.get("/metrics")).text
    assert "org-secret-id" not in body
    assert "org-two" not in body
    assert "organization" not in body.replace("Organizations with", "")


@pytest.mark.asyncio
async def test_budget_level_counts_reflect_month_to_date_spend(client: AsyncClient, db_session, seeded):
    db_session.add(_event(cost="0.60"))  # org-secret-id now at $1.10 of $1.00
    await db_session.commit()
    body = (await client.get("/metrics")).text
    assert 'revora_ai_budget_orgs{level="critical"} 1' in body
    assert 'revora_ai_budget_orgs{level="ok"} 1' in body


def test_label_values_are_escaped():
    body = ai_metrics.render(
        {
            "calls": {('we"ird', "model\\x\nnext", "success"): 1},
            "cost": {},
            "unpriced": 0,
            "fallback": 0,
            "latencies": {},
            "budget_levels": {},
        }
    )
    assert 'provider="we\\"ird",model="model\\\\x\\nnext"' in body
    assert "\nnext" not in body.replace("\\nnext", "")


@pytest.mark.asyncio
async def test_model_cardinality_is_capped(client: AsyncClient, db_session, monkeypatch):
    monkeypatch.setattr(ai_metrics, "MAX_MODEL_SERIES", 2)
    for i, n in enumerate([5, 4, 1, 1]):
        for _ in range(n):
            db_session.add(_event(model=f"m{i}", org=None))
    await db_session.commit()

    body = (await client.get("/metrics")).text
    assert 'model="m0",outcome="success"} 5' in body
    assert 'model="m1",outcome="success"} 4' in body
    assert 'model="other",outcome="success"} 2' in body
    assert 'model="m2"' not in body and 'model="m3"' not in body
