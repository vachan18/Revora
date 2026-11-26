"""Aggregated v1 Router."""

from fastapi import APIRouter

from app.api.v1.ai_usage import router as ai_usage_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.audit_logs import router as audit_logs_router
from app.api.v1.auth import router as auth_router
from app.api.v1.findings import router as findings_router
from app.api.v1.fix_proposals import router as fix_proposals_router
from app.api.v1.health import router as health_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.mcp import router as mcp_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.pull_requests import router as pull_requests_router
from app.api.v1.repositories import router as repositories_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.settings import router as settings_router
from app.api.v1.test_suggestions import router as test_suggestions_router
from app.api.v1.users import router as users_router
from app.api.v1.webhooks import router as webhooks_router

api_v1_router = APIRouter()

api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(audit_logs_router)
api_v1_router.include_router(repositories_router)
api_v1_router.include_router(pull_requests_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(findings_router)
api_v1_router.include_router(settings_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(ai_usage_router)
api_v1_router.include_router(webhooks_router)
api_v1_router.include_router(integrations_router)
api_v1_router.include_router(fix_proposals_router)
api_v1_router.include_router(test_suggestions_router)
api_v1_router.include_router(mcp_router)
api_v1_router.include_router(notifications_router)

