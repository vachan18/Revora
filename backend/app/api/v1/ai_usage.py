"""AI usage, cost, latency and quality API (Issue #117).

Organization-wide spend is admin-only. Per-review usage lives on the reviews router and
follows normal repository access.
"""

from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_rate_limit, require_role
from app.core.database import get_db
from app.core.exceptions import PermissionDeniedError
from app.core.security import Role
from app.schemas.ai_usage import (
    AIBudgetStatus,
    AIBudgetUpdate,
    AIModelQualityReport,
    AIReviewCost,
    AIUsageSummary,
)
from app.schemas.auth import UserSession
from app.services.ai_budget_service import AIBudgetService
from app.services.ai_usage_service import (
    DEFAULT_WINDOW_DAYS,
    MAX_TOP_REVIEWS,
    MAX_WINDOW_DAYS,
    AIUsageService,
)
from app.services.audit_service import AuditService

router = APIRouter(prefix="/ai-usage", tags=["AI Usage"], dependencies=[Depends(check_rate_limit)])

_admin = require_role([Role.ADMIN])
_days = Query(DEFAULT_WINDOW_DAYS, ge=1, le=MAX_WINDOW_DAYS, description="Look-back window in days")


def _organization_id(current_session: UserSession) -> str:
    if not current_session.organization_id:
        raise PermissionDeniedError("Current user does not belong to any organization.")
    return current_session.organization_id


@router.get("/summary", response_model=AIUsageSummary, status_code=status.HTTP_200_OK)
async def get_ai_usage_summary(
    days: int = _days,
    current_session: UserSession = Depends(_admin),
    db: AsyncSession = Depends(get_db),
) -> AIUsageSummary:
    """Organization AI calls, tokens, estimated cost, latency, error and fallback rates."""
    return await AIUsageService(db).org_summary(_organization_id(current_session), days)


@router.get("/reviews", response_model=List[AIReviewCost], status_code=status.HTTP_200_OK)
async def get_ai_usage_top_reviews(
    days: int = _days,
    limit: int = Query(10, ge=1, le=MAX_TOP_REVIEWS),
    current_session: UserSession = Depends(_admin),
    db: AsyncSession = Depends(get_db),
) -> List[AIReviewCost]:
    """Most expensive reviews in the window."""
    return await AIUsageService(db).top_reviews_by_cost(_organization_id(current_session), days, limit)


@router.get("/models", response_model=AIModelQualityReport, status_code=status.HTTP_200_OK)
async def get_ai_model_quality(
    days: int = _days,
    current_session: UserSession = Depends(_admin),
    db: AsyncSession = Depends(get_db),
) -> AIModelQualityReport:
    """Per provider/model production finding quality, review cost and latest benchmark."""
    return await AIUsageService(db).model_quality(_organization_id(current_session), days)


@router.get("/budget", response_model=AIBudgetStatus, status_code=status.HTTP_200_OK)
async def get_ai_budget(
    current_session: UserSession = Depends(_admin),
    db: AsyncSession = Depends(get_db),
) -> AIBudgetStatus:
    """Monthly budget, month-to-date estimated spend and current alert level."""
    return await AIBudgetService(db).status(_organization_id(current_session))


@router.put("/budget", response_model=AIBudgetStatus, status_code=status.HTTP_200_OK)
async def update_ai_budget(
    payload: AIBudgetUpdate,
    current_session: UserSession = Depends(_admin),
    db: AsyncSession = Depends(get_db),
) -> AIBudgetStatus:
    """Create or update the monthly budget. Alert-only: reviews are never blocked."""
    organization_id = _organization_id(current_session)
    service = AIBudgetService(db)
    budget = await service.upsert_budget(organization_id, payload, current_session.user_id)
    await AuditService(db).record_event(
        action="AI_BUDGET_UPDATED",
        resource_type="organization_ai_budget",
        resource_id=budget.id,
        organization_id=organization_id,
        user_id=current_session.user_id,
        details={
            "monthly_budget_usd": str(payload.monthly_budget_usd),
            "warning_threshold_pct": payload.warning_threshold_pct,
            "critical_threshold_pct": payload.critical_threshold_pct,
            "enabled": payload.enabled,
        },
    )
    # Lowering the budget below current spend should alert now, not on the next AI call.
    await service.check_and_alert(organization_id)
    return await service.status(organization_id)
