"""API Endpoints for AI Test Generation and Review (Phase 7.4)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, verify_repository_access
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import UserSession
from app.schemas.test_suggestion import (
    TestGenerateRequest,
    TestReviewRequest,
    TestSuggestionRead,
)
from app.services.pull_request_service import PullRequestService
from app.services.test_suggestion_service import TestSuggestionService

router = APIRouter(tags=["AI Test Generation"])


@router.post("/pull-requests/{pull_request_id}/generate-tests", response_model=List[TestSuggestionRead], status_code=status.HTTP_201_CREATED)
async def generate_tests(
    pull_request_id: str,
    body: Optional[TestGenerateRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate unit and security test fixtures for changed functions in a Pull Request."""
    pr_service = PullRequestService(db)
    pr = await pr_service.get_by_id(pull_request_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(pr.repository_id, session, db)

    service = TestSuggestionService(db)
    framework = body.framework if body and body.framework else "pytest"
    include_sec = body.include_security_tests if body else True
    include_edge = body.include_edge_cases if body else True

    return await service.generate_tests_for_pr(
        pull_request_id=pull_request_id,
        framework=framework,
        include_security=include_sec,
        include_edge_cases=include_edge,
    )


@router.get("/pull-requests/{pull_request_id}/tests", response_model=List[TestSuggestionRead])
async def list_tests_for_pr(
    pull_request_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all generated test fixtures for a Pull Request."""
    pr_service = PullRequestService(db)
    pr = await pr_service.get_by_id(pull_request_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(pr.repository_id, session, db)

    service = TestSuggestionService(db)
    return await service.get_tests_for_pr(pull_request_id)


@router.post("/tests/{test_id}/review", response_model=TestSuggestionRead)
async def review_test_suggestion(
    test_id: str,
    body: TestReviewRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Review and accept or reject a generated test suggestion."""
    service = TestSuggestionService(db)
    suggestion = await service.get_test_by_id(test_id)
    if current_user.organization_id:
        session = UserSession(user_id=current_user.id, email=current_user.email, role=current_user.role, organization_id=current_user.organization_id)
        await verify_repository_access(suggestion.repository_id, session, db)

    return await service.review_test_suggestion(
        suggestion_id=test_id,
        action=body.action,
        reviewed_by=current_user.email,
        feedback_notes=body.feedback_notes,
    )
