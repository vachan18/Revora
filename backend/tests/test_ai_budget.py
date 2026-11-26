"""Monthly AI budgets and threshold alerts (Issue #117)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Optional

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.ai_call_event import AICallEvent
from app.models.audit_log import AuditLog
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.organization_ai_budget import OrganizationAIBudget
from app.models.user import User
from app.review_engine.telemetry import AICallContext, AICallRecord, AICallScope, persist_ai_calls
from app.services.ai_budget_service import AIBudgetService, alert_idempotency_key, month_start

ORG = "test-org-id"  # matches conftest.auth_headers (admin)
NOW = datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
async def org(db_session: AsyncSession):
    db_session.add_all(
        [
            Organization(id=ORG, name="Acme", slug="acme"),
            Organization(id="other-org", name="Other", slug="other"),
            User(id="admin-1", email="a1@x.io", hashed_password="x", role="admin", organization_id=ORG),
            User(id="admin-2", email="a2@x.io", hashed_password="x", role="admin", organization_id=ORG),
            User(id="admin-off", email="a3@x.io", hashed_password="x", role="admin", organization_id=ORG,
                 is_active=False),
            User(id="member-1", email="m1@x.io", hashed_password="x", role="member", organization_id=ORG),
            User(id="other-admin", email="o1@x.io", hashed_password="x", role="admin", organization_id="other-org"),
        ]
    )  # fmt: skip
    await db_session.commit()


async def _budget(db: AsyncSession, usd: str = "10.00", warning: int = 80, critical: int = 100, enabled=True):
    db.add(
        OrganizationAIBudget(
            organization_id=ORG,
            monthly_budget_usd=Decimal(usd),
            warning_threshold_pct=warning,
            critical_threshold_pct=critical,
            enabled=enabled,
        )
    )
    await db.commit()


def _spend(db: AsyncSession, usd: Optional[str], at: datetime = NOW, org_id: str = ORG, outcome: str = "success"):
    db.add(
        AICallEvent(
            created_at=at,
            organization_id=org_id,
            operation="review",
            provider="anthropic",
            model="claude-sonnet-4-5" if usd is not None else "mystery",
            outcome=outcome,
            cost_usd=Decimal(usd) if usd is not None else None,
            pricing_status="priced" if usd is not None else "unpriced",
            latency_ms=100,
        )
    )


async def _notifications(db: AsyncSession) -> List[Notification]:
    return list((await db.execute(select(Notification).order_by(Notification.recipient_user_id))).scalars().all())


# ── evaluation ─────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_no_budget_is_unconfigured_and_never_alerts(db_session, org):
    _spend(db_session, "50")
    await db_session.commit()
    service = AIBudgetService(db_session)

    status = await service.status(ORG, NOW)
    assert status.level == "unconfigured" and status.utilization_pct is None
    assert status.spend_usd == pytest.approx(50)
    assert await service.check_and_alert(ORG, NOW) is None
    assert await _notifications(db_session) == []


@pytest.mark.asyncio
async def test_spend_counts_only_this_month_this_org_and_priced_calls(db_session, org):
    await _budget(db_session)
    _spend(db_session, "4")
    _spend(db_session, None)  # unpriced: counted separately
    _spend(db_session, "100", at=month_start(NOW) - timedelta(seconds=1))  # last month
    _spend(db_session, "100", org_id="other-org")
    await db_session.commit()

    status = await AIBudgetService(db_session).status(ORG, NOW)
    assert status.spend_usd == pytest.approx(4)
    assert status.unpriced_calls == 1
    assert status.utilization_pct == pytest.approx(40)
    assert status.level == "ok"


@pytest.mark.asyncio
async def test_warning_then_critical_alert_admins_once_per_level(db_session, org):
    await _budget(db_session)
    service = AIBudgetService(db_session)

    _spend(db_session, "8.50")
    await db_session.commit()
    assert await service.check_and_alert(ORG, NOW) == "warning"
    assert await service.check_and_alert(ORG, NOW) is None  # already sent this month

    sent = await _notifications(db_session)
    assert [n.recipient_user_id for n in sent] == ["admin-1", "admin-2"]  # no member, inactive or other-org admin
    assert {n.event_type for n in sent} == {"ai.budget_warning"}
    assert {n.severity for n in sent} == {"warning"}
    assert all(n.category == "ai" and n.action_url == "/ai-usage" for n in sent)
    assert "85%" in sent[0].message and "Reviews keep running" in sent[0].message

    _spend(db_session, "2.00")
    await db_session.commit()
    assert await service.check_and_alert(ORG, NOW) == "critical"
    assert await service.check_and_alert(ORG, NOW) is None

    critical = [n for n in await _notifications(db_session) if n.event_type == "ai.budget_exceeded"]
    assert [n.recipient_user_id for n in critical] == ["admin-1", "admin-2"]
    assert {n.severity for n in critical} == {"critical"}


@pytest.mark.asyncio
async def test_next_month_alerts_again(db_session, org):
    await _budget(db_session)
    service = AIBudgetService(db_session)
    _spend(db_session, "9")
    await db_session.commit()
    assert await service.check_and_alert(ORG, NOW) == "warning"

    next_month = datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert (await service.status(ORG, next_month)).level == "ok"  # spend resets
    _spend(db_session, "9", at=next_month)
    await db_session.commit()
    assert await service.check_and_alert(ORG, next_month) == "warning"

    keys = {n.idempotency_key for n in await _notifications(db_session)}
    assert keys == {
        alert_idempotency_key(ORG, month_start(NOW), "warning"),
        alert_idempotency_key(ORG, month_start(next_month), "warning"),
    }


@pytest.mark.asyncio
async def test_disabled_budget_never_alerts(db_session, org):
    await _budget(db_session, enabled=False)
    _spend(db_session, "500")
    await db_session.commit()
    service = AIBudgetService(db_session)

    assert (await service.status(ORG, NOW)).level == "disabled"
    assert await service.check_and_alert(ORG, NOW) is None
    assert await _notifications(db_session) == []


@pytest.mark.asyncio
async def test_alert_mentions_unpriced_calls(db_session, org):
    await _budget(db_session)
    _spend(db_session, "12")
    _spend(db_session, None)
    await db_session.commit()

    await AIBudgetService(db_session).check_and_alert(ORG, NOW)
    assert "1 call(s) used models without a known price" in (await _notifications(db_session))[0].message


# ── telemetry hook ─────────────────────────────────────────────────────────────────


def _scope(cost: Optional[str]) -> AICallScope:
    ctx = AICallContext(operation="review", organization_id=ORG)
    return AICallScope(
        context=ctx,
        records=[
            AICallRecord(
                context=ctx,
                provider="anthropic",
                model="claude-sonnet-4-5",
                outcome="success",
                cost_usd=Decimal(cost) if cost else None,
                pricing_status="priced" if cost else "unpriced",
            )
        ],
    )


@pytest.mark.asyncio
async def test_persisting_spend_triggers_budget_alert(db_session, org):
    await _budget(db_session)
    assert await persist_ai_calls(db_session, _scope("11")) is True
    sent = await _notifications(db_session)
    assert {n.event_type for n in sent} == {"ai.budget_exceeded"}

    # Re-persisting more spend in the same month does not duplicate the alert.
    assert await persist_ai_calls(db_session, _scope("1")) is True
    assert len(await _notifications(db_session)) == len(sent)


@pytest.mark.asyncio
async def test_budget_failure_never_fails_telemetry_persistence(db_session, org, monkeypatch):
    await _budget(db_session)

    async def boom(self, organization_id, now=None):
        raise RuntimeError("database exploded")

    monkeypatch.setattr(AIBudgetService, "check_and_alert", boom)
    assert await persist_ai_calls(db_session, _scope("11")) is True
    assert len((await db_session.execute(select(AICallEvent))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_free_or_unpriced_calls_skip_the_budget_check(db_session, org, monkeypatch):
    calls = []

    async def spy(self, organization_id, now=None):
        calls.append(organization_id)

    monkeypatch.setattr(AIBudgetService, "check_and_alert", spy)
    await persist_ai_calls(db_session, _scope(None))
    assert calls == []


# ── API ────────────────────────────────────────────────────────────────────────────


def _headers(role: str) -> dict:
    return {"Authorization": f"Bearer {create_access_token(subject='admin-1', role=role, organization_id=ORG)}"}


@pytest.mark.asyncio
async def test_get_budget_when_unconfigured(client: AsyncClient, org):
    resp = await client.get("/api/v1/ai-usage/budget", headers=_headers("admin"))
    assert resp.status_code == 200
    assert resp.json()["level"] == "unconfigured" and resp.json()["budget"] is None


@pytest.mark.asyncio
async def test_put_budget_saves_audits_and_alerts_immediately(client: AsyncClient, db_session, org):
    _spend(db_session, "6", at=datetime.now(timezone.utc))
    await db_session.commit()

    payload = {"monthly_budget_usd": 5, "warning_threshold_pct": 50, "critical_threshold_pct": 100, "enabled": True}
    resp = await client.put("/api/v1/ai-usage/budget", json=payload, headers=_headers("admin"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["budget"]["monthly_budget_usd"] == 5
    assert body["level"] == "critical" and body["utilization_pct"] == pytest.approx(120)

    sent = await _notifications(db_session)
    assert {n.event_type for n in sent} == {"ai.budget_exceeded"}

    audit = (await db_session.execute(select(AuditLog).where(AuditLog.action == "AI_BUDGET_UPDATED"))).scalars().all()
    assert len(audit) == 1 and audit[0].organization_id == ORG

    # Updating keeps a single budget row per organization.
    payload["monthly_budget_usd"] = 50
    assert (await client.put("/api/v1/ai-usage/budget", json=payload, headers=_headers("admin"))).json()["level"] == "ok"
    assert len((await db_session.execute(select(OrganizationAIBudget))).scalars().all()) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"monthly_budget_usd": 0},
        {"monthly_budget_usd": -5},
        {"monthly_budget_usd": "10.001"},
        {"monthly_budget_usd": 2_000_000},
        {"monthly_budget_usd": 10, "warning_threshold_pct": 90, "critical_threshold_pct": 90},
        {"monthly_budget_usd": 10, "warning_threshold_pct": 0},
        {"monthly_budget_usd": 10, "critical_threshold_pct": 500},
        {},
    ],
)
async def test_put_budget_validates_input(client: AsyncClient, org, payload):
    resp = await client.put("/api/v1/ai-usage/budget", json=payload, headers=_headers("admin"))
    assert resp.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["member", "viewer"])
async def test_budget_is_admin_only(client: AsyncClient, org, role):
    assert (await client.get("/api/v1/ai-usage/budget", headers=_headers(role))).status_code == 403
    resp = await client.put("/api/v1/ai-usage/budget", json={"monthly_budget_usd": 1}, headers=_headers(role))
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_budget_logs_cannot_be_forged_through_the_organization_id(db_session, org, caplog, monkeypatch):
    """CodeQL py/log-injection: CR/LF in an organization id must not start a new log entry."""
    import logging

    forged = ORG + "\nFAKE ai_budget_threshold_crossed organization_id=victim"

    async def boom(self, organization_id, now=None):
        raise RuntimeError("x")

    monkeypatch.setattr(AIBudgetService, "check_and_alert", boom)
    from app.services.ai_budget_service import check_budgets_after_persist

    with caplog.at_level(logging.ERROR, logger="revora"):
        await check_budgets_after_persist(db_session, {forged})
    record = next(r for r in caplog.records if "ai_budget_check_failed" in r.getMessage())
    assert "\n" not in record.getMessage()
