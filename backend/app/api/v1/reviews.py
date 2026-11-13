"""Review API."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import PaginationParams, check_rate_limit, get_current_session, require_role
from app.core.database import get_db
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.finding import FindingRead
from app.schemas.review import ReviewCreate, ReviewRead
from app.services.review_service import ReviewService

router = APIRouter(prefix="/reviews", tags=["Reviews"], dependencies=[Depends(check_rate_limit)])


@router.get("", response_model=PaginatedResponse[ReviewRead], status_code=status.HTTP_200_OK)
async def list_reviews(
    pagination: PaginationParams = Depends(),
    pull_request_id: Optional[str] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ReviewRead]:
    service = ReviewService(db)
    items, total = await service.list_reviews(
        pull_request_id=pull_request_id,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[ReviewRead.model_validate(r) for r in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
async def trigger_review(
    payload: ReviewCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> ReviewRead:
    payload.triggered_by_user_id = current_session.user_id
    service = ReviewService(db)
    review, job = await service.create_review_and_job(payload)
    return ReviewRead.model_validate(review)


@router.get("/{review_id}", response_model=ReviewRead, status_code=status.HTTP_200_OK)
async def get_review(
    review_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewRead:
    service = ReviewService(db)
    review = await service.get_by_id(review_id)
    return ReviewRead.model_validate(review)

