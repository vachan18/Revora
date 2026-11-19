"""Settings API."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    check_rate_limit,
    get_current_session,
    require_role,
    verify_repository_access,
)
from app.core.database import get_db
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.notification import (
    NotificationPreferenceRead,
    NotificationPreferenceUpdate,
)
from app.schemas.settings import (
    AIProviderCreate,
    AIProviderRead,
    AIProviderTestResult,
    ReviewConfigurationRead,
    ReviewConfigurationUpdate,
)
from app.services.notification_service import NotificationService
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/settings", tags=["Settings"], dependencies=[Depends(check_rate_limit)])


@router.get("/repositories/{repository_id}/config", response_model=ReviewConfigurationRead, status_code=status.HTTP_200_OK)
async def get_repository_config(
    repository_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> ReviewConfigurationRead:
    await verify_repository_access(repository_id, current_session, db)
    service = SettingsService(db)
    config = await service.get_repo_config(repository_id)
    return ReviewConfigurationRead.model_validate(config)


@router.patch("/repositories/{repository_id}/config", response_model=ReviewConfigurationRead, status_code=status.HTTP_200_OK)
async def update_repository_config(
    repository_id: str,
    payload: ReviewConfigurationUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> ReviewConfigurationRead:
    await verify_repository_access(repository_id, current_session, db)
    service = SettingsService(db)
    config = await service.update_repo_config(repository_id, payload)
    return ReviewConfigurationRead.model_validate(config)


@router.get("/ai-providers", response_model=List[AIProviderRead], status_code=status.HTTP_200_OK)
async def list_ai_providers(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[AIProviderRead]:
    service = SettingsService(db)
    return await service.list_ai_providers(current_session.organization_id)


@router.post("/ai-providers", response_model=AIProviderRead, status_code=status.HTTP_201_CREATED)
async def create_ai_provider(
    payload: AIProviderCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> AIProviderRead:
    service = SettingsService(db)
    return await service.create_ai_provider(payload, current_session.organization_id)


@router.delete("/ai-providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ai_provider(
    provider_id: str,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    service = SettingsService(db)
    await service.delete_ai_provider(provider_id, current_session.organization_id)


@router.patch("/ai-providers/{provider_id}/toggle", response_model=AIProviderRead, status_code=status.HTTP_200_OK)
async def toggle_ai_provider(
    provider_id: str,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> AIProviderRead:
    service = SettingsService(db)
    return await service.toggle_ai_provider(provider_id, current_session.organization_id)


@router.post("/ai-providers/{provider_id}/test", response_model=AIProviderTestResult, status_code=status.HTTP_200_OK)
async def test_ai_provider(
    provider_id: str,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> AIProviderTestResult:
    service = SettingsService(db)
    res = await service.test_ai_provider(provider_id, current_session.organization_id)
    return AIProviderTestResult(**res)


@router.get("/notifications", response_model=NotificationPreferenceRead, status_code=status.HTTP_200_OK)
async def get_user_notification_preferences(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferenceRead:
    """Fetch user notification preferences (Issue #95)."""
    service = NotificationService(db)
    pref = await service.get_or_create_preferences(current_session.user_id)
    return NotificationPreferenceRead.model_validate(pref)


@router.put("/notifications", response_model=NotificationPreferenceRead, status_code=status.HTTP_200_OK)
async def update_user_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferenceRead:
    """Persist user notification preferences (Issue #95)."""
    service = NotificationService(db)
    pref = await service.update_preferences(current_session.user_id, payload)
    return NotificationPreferenceRead.model_validate(pref)


