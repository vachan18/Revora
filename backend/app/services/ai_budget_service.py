"""Monthly AI spend budgets and threshold alerts (Issue #117).

Budgets are alert-only: crossing a threshold never blocks or degrades reviews.

* Spend is the sum of *priced* AI calls in the current UTC calendar month. Unpriced calls
  (unknown model, or no usage reported) cannot be costed; their count is reported next
  to the spend and mentioned in alerts, so under-counting is visible rather than silent.
* ``check_and_alert`` runs after AI call telemetry is persisted and after a budget is
  saved. When utilisation reaches the warning or critical threshold, each active org
  admin gets one in-app notification per level per month. The notification
  ``idempotency_key`` (unique per recipient) makes this exactly-once even when several
  workers cross the threshold together.
* Warning alerts use category ``ai`` and follow each admin's ``notify_ai_failures``
  preference; critical alerts are never suppressed (NotificationService rule).
"""

import contextlib
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Optional, Tuple

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.core.sanitizer import sanitize_log_value
from app.models.ai_call_event import AICallEvent
from app.models.notification import Notification
from app.models.organization_ai_budget import OrganizationAIBudget
from app.models.user import User
from app.review_engine.telemetry import OUTCOME_SUCCESS
from app.schemas.ai_usage import AIBudgetRead, AIBudgetStatus, AIBudgetUpdate
from app.services.ai_usage_service import to_usd

LEVEL_UNCONFIGURED = "unconfigured"
LEVEL_DISABLED = "disabled"
LEVEL_OK = "ok"
LEVEL_WARNING = "warning"
LEVEL_CRITICAL = "critical"

ALERT_EVENT_TYPES = {LEVEL_WARNING: "ai.budget_warning", LEVEL_CRITICAL: "ai.budget_exceeded"}


def month_start(now: Optional[datetime] = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def classify(utilization_pct: float, budget: OrganizationAIBudget) -> str:
    if utilization_pct >= budget.critical_threshold_pct:
        return LEVEL_CRITICAL
    if utilization_pct >= budget.warning_threshold_pct:
        return LEVEL_WARNING
    return LEVEL_OK


def alert_idempotency_key(organization_id: str, start: datetime, level: str) -> str:
    return f"ai_budget:{organization_id}:{start:%Y-%m}:{level}"


def _budget_read(budget: OrganizationAIBudget) -> AIBudgetRead:
    return AIBudgetRead(
        monthly_budget_usd=float(budget.monthly_budget_usd),
        warning_threshold_pct=budget.warning_threshold_pct,
        critical_threshold_pct=budget.critical_threshold_pct,
        enabled=budget.enabled,
        updated_at=budget.updated_at,
    )


class AIBudgetService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_budget(self, organization_id: str) -> Optional[OrganizationAIBudget]:
        return (
            await self.session.execute(
                select(OrganizationAIBudget).where(OrganizationAIBudget.organization_id == organization_id)
            )
        ).scalar_one_or_none()

    async def month_to_date(self, organization_id: str, now: Optional[datetime] = None) -> Tuple[Decimal, int]:
        """(priced spend, unpriced successful calls) for the current UTC month."""
        unpriced = case((and_(AICallEvent.outcome == OUTCOME_SUCCESS, AICallEvent.cost_usd.is_(None)), 1), else_=0)
        row = (
            await self.session.execute(
                select(
                    func.coalesce(func.sum(AICallEvent.cost_usd), 0).label("spend"),
                    func.coalesce(func.sum(unpriced), 0).label("unpriced"),
                ).where(
                    AICallEvent.organization_id == organization_id,
                    AICallEvent.created_at >= month_start(now),
                )
            )
        ).one()
        return Decimal(str(row.spend)), int(row.unpriced)

    async def status(self, organization_id: str, now: Optional[datetime] = None) -> AIBudgetStatus:
        budget = await self.get_budget(organization_id)
        spend, unpriced = await self.month_to_date(organization_id, now)
        utilization: Optional[float] = None
        if budget is None:
            level = LEVEL_UNCONFIGURED
        else:
            utilization = round(float(spend / Decimal(budget.monthly_budget_usd) * 100), 2)
            level = classify(utilization, budget) if budget.enabled else LEVEL_DISABLED
        return AIBudgetStatus(
            budget=_budget_read(budget) if budget else None,
            month_start=month_start(now),
            spend_usd=to_usd(spend) or 0.0,
            unpriced_calls=unpriced,
            utilization_pct=utilization,
            level=level,  # type: ignore[arg-type]
        )

    async def upsert_budget(
        self, organization_id: str, payload: AIBudgetUpdate, user_id: Optional[str]
    ) -> OrganizationAIBudget:
        budget = await self.get_budget(organization_id)
        if budget is None:
            budget = OrganizationAIBudget(organization_id=organization_id)
            self.session.add(budget)
        budget.monthly_budget_usd = payload.monthly_budget_usd
        budget.warning_threshold_pct = payload.warning_threshold_pct
        budget.critical_threshold_pct = payload.critical_threshold_pct
        budget.enabled = payload.enabled
        budget.updated_by_user_id = user_id
        await self.session.commit()
        await self.session.refresh(budget)
        return budget

    async def check_and_alert(self, organization_id: str, now: Optional[datetime] = None) -> Optional[str]:
        """Notify org admins the first time this month spend reaches a threshold.

        Returns the level alerted, or None when nothing new was sent.
        """
        status = await self.status(organization_id, now)
        if status.level not in ALERT_EVENT_TYPES or status.budget is None:
            return None

        key = alert_idempotency_key(organization_id, status.month_start, status.level)
        already_sent = (
            await self.session.execute(select(Notification.id).where(Notification.idempotency_key == key).limit(1))
        ).first()
        if already_sent:
            return None

        admin_ids = (
            (
                await self.session.execute(
                    select(User.id).where(
                        User.organization_id == organization_id,
                        User.role == "admin",
                        User.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )

        budget = status.budget
        threshold = budget.critical_threshold_pct if status.level == LEVEL_CRITICAL else budget.warning_threshold_pct
        title = "AI spend budget exceeded" if status.level == LEVEL_CRITICAL else "AI spend approaching budget"
        message = (
            f"Estimated AI spend this month is ${status.spend_usd:,.2f} of the ${budget.monthly_budget_usd:,.2f} "
            f"budget ({status.utilization_pct:.0f}%, threshold {threshold}%). Reviews keep running."
        )
        if status.unpriced_calls:
            message += f" {status.unpriced_calls} call(s) used models without a known price and are not included."

        logger.warning(
            "ai_budget_threshold_crossed organization_id=%s level=%s utilization_pct=%.1f threshold_pct=%s "
            "unpriced_calls=%s recipients=%s",
            sanitize_log_value(organization_id),
            status.level,
            status.utilization_pct or 0.0,
            threshold,
            status.unpriced_calls,
            len(admin_ids),
        )

        from app.services.notification_service import NotificationService

        notifications = NotificationService(self.session)
        for admin_id in admin_ids:
            await notifications.create_and_dispatch(
                recipient_user_id=admin_id,
                event_type=ALERT_EVENT_TYPES[status.level],
                category="ai",
                severity=status.level,
                title=title,
                message=message,
                organization_id=organization_id,
                action_url="/ai-usage",
                source_module="ai_budget",
                idempotency_key=key,
            )
        return status.level

    async def level_counts(self, now: Optional[datetime] = None) -> Dict[str, int]:
        """Number of organizations at each budget level (enabled budgets only), for /metrics."""
        start = month_start(now)
        spend = (
            select(
                AICallEvent.organization_id.label("organization_id"),
                func.sum(AICallEvent.cost_usd).label("spend"),
            )
            .where(AICallEvent.created_at >= start, AICallEvent.organization_id.is_not(None))
            .group_by(AICallEvent.organization_id)
            .subquery()
        )
        rows = (
            await self.session.execute(
                select(OrganizationAIBudget, spend.c.spend)
                .outerjoin(spend, spend.c.organization_id == OrganizationAIBudget.organization_id)
                .where(OrganizationAIBudget.enabled.is_(True))
            )
        ).all()
        counts = {LEVEL_OK: 0, LEVEL_WARNING: 0, LEVEL_CRITICAL: 0}
        for budget, org_spend in rows:
            used = Decimal(str(org_spend or 0))
            utilization = float(used / Decimal(budget.monthly_budget_usd) * 100)
            counts[classify(utilization, budget)] += 1
        return counts


async def check_budgets_after_persist(session: AsyncSession, organization_ids: set) -> None:
    """Telemetry hook: never raises, so a budget problem cannot fail the AI call's owner."""
    for organization_id in organization_ids:
        try:
            await AIBudgetService(session).check_and_alert(organization_id)
        except Exception as exc:
            logger.error(
                "ai_budget_check_failed organization_id=%s error_type=%s",
                sanitize_log_value(organization_id),
                type(exc).__name__,
            )
            with contextlib.suppress(Exception):
                await session.rollback()
