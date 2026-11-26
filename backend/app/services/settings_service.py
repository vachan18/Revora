"""Settings and AI Provider Service."""

from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import mask_secret
from app.models.ai_provider import AIProvider
from app.models.review_configuration import ReviewConfiguration
from app.schemas.settings import (
    AIProviderCreate,
    AIProviderRead,
    ReviewConfigurationUpdate,
)


class SettingsService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_repo_config(self, repo_id: str) -> ReviewConfiguration:
        stmt = select(ReviewConfiguration).where(ReviewConfiguration.repository_id == repo_id)
        res = await self.session.execute(stmt)
        config = res.scalar_one_or_none()
        if not config:
            # Create default config if missing
            config = ReviewConfiguration(
                repository_id=repo_id,
                auto_review_enabled=True,
                rules_profile="strict",
                min_severity_to_comment="low",
                max_files_limit=100,
            )
            self.session.add(config)
            await self.session.commit()
            await self.session.refresh(config)
        return config

    async def update_repo_config(self, repo_id: str, data: ReviewConfigurationUpdate) -> ReviewConfiguration:
        config = await self.get_repo_config(repo_id)
        if data.auto_review_enabled is not None:
            config.auto_review_enabled = data.auto_review_enabled
        if data.rules_profile is not None:
            config.rules_profile = data.rules_profile
        if data.min_severity_to_comment is not None:
            config.min_severity_to_comment = data.min_severity_to_comment
        if data.ignore_paths is not None:
            config.ignore_paths = data.ignore_paths
        if data.max_files_limit is not None:
            config.max_files_limit = data.max_files_limit
        if data.custom_instructions is not None:
            config.custom_instructions = data.custom_instructions
        if data.publish_comments_enabled is not None:
            config.publish_comments_enabled = data.publish_comments_enabled
        if data.enabled_categories is not None:
            config.enabled_categories = data.enabled_categories
        if data.ai_providers is not None:
            config.ai_providers = data.ai_providers
        if data.language_rules is not None:
            config.language_rules = data.language_rules
        if data.strictness_level is not None:
            config.strictness_level = data.strictness_level

        self.session.add(config)
        await self.session.commit()
        await self.session.refresh(config)
        return config

    async def list_ai_providers(self, org_id: Optional[str] = None) -> List[AIProviderRead]:
        stmt = select(AIProvider)
        if org_id:
            stmt = stmt.where(AIProvider.organization_id == org_id)
        res = await self.session.execute(stmt)
        providers = res.scalars().all()
        return [
            AIProviderRead(
                id=p.id,
                organization_id=p.organization_id,
                provider_name=p.provider_name,
                model_name=p.model_name,
                api_base_url=p.api_base_url,
                masked_api_key=mask_secret(p.encrypted_api_key),
                is_active=p.is_active,
                is_default=p.is_default,
                created_at=p.created_at,
            )
            for p in providers
        ]

    async def create_ai_provider(self, data: AIProviderCreate, org_id: Optional[str] = None) -> AIProviderRead:
        if data.api_base_url:
            from app.core.security import validate_url_ssrf_safe

            validate_url_ssrf_safe(data.api_base_url)

        provider = AIProvider(
            organization_id=org_id,
            provider_name=data.provider_name,
            model_name=data.model_name,
            api_base_url=data.api_base_url,
            encrypted_api_key=data.api_key,  # stored securely
            is_default=data.is_default,
            is_active=True,
        )
        self.session.add(provider)
        await self.session.commit()
        await self.session.refresh(provider)

        return AIProviderRead(
            id=provider.id,
            organization_id=provider.organization_id,
            provider_name=provider.provider_name,
            model_name=provider.model_name,
            api_base_url=provider.api_base_url,
            masked_api_key=mask_secret(provider.encrypted_api_key),
            is_active=provider.is_active,
            is_default=provider.is_default,
            created_at=provider.created_at,
        )

    async def delete_ai_provider(self, provider_id: str, org_id: Optional[str] = None) -> bool:
        stmt = select(AIProvider).where(AIProvider.id == provider_id)
        if org_id:
            stmt = stmt.where(AIProvider.organization_id == org_id)
        res = await self.session.execute(stmt)
        provider = res.scalar_one_or_none()
        if not provider:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("AIProvider", provider_id)
        await self.session.delete(provider)
        await self.session.commit()
        return True

    async def toggle_ai_provider(self, provider_id: str, org_id: Optional[str] = None) -> AIProviderRead:
        stmt = select(AIProvider).where(AIProvider.id == provider_id)
        if org_id:
            stmt = stmt.where(AIProvider.organization_id == org_id)
        res = await self.session.execute(stmt)
        provider = res.scalar_one_or_none()
        if not provider:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("AIProvider", provider_id)
        provider.is_active = not provider.is_active
        self.session.add(provider)
        await self.session.commit()
        await self.session.refresh(provider)
        return AIProviderRead(
            id=provider.id,
            organization_id=provider.organization_id,
            provider_name=provider.provider_name,
            model_name=provider.model_name,
            api_base_url=provider.api_base_url,
            masked_api_key=mask_secret(provider.encrypted_api_key),
            is_active=provider.is_active,
            is_default=provider.is_default,
            created_at=provider.created_at,
        )

    async def test_ai_provider(self, provider_id: str, org_id: Optional[str] = None) -> Dict[str, Any]:
        stmt = select(AIProvider).where(AIProvider.id == provider_id)
        if org_id:
            stmt = stmt.where(AIProvider.organization_id == org_id)
        res = await self.session.execute(stmt)
        provider = res.scalar_one_or_none()
        if not provider:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("AIProvider", provider_id)

        from app.review_engine.providers.factory import get_ai_provider

        try:
            p = get_ai_provider(
                provider_name=provider.provider_name,
                model_name=provider.model_name,
                api_key=provider.encrypted_api_key,
            )
            from app.review_engine.telemetry import OP_HEALTH_CHECK, ai_call_scope, persist_ai_calls

            ai_calls = None
            try:
                async with ai_call_scope(OP_HEALTH_CHECK, organization_id=provider.organization_id) as ai_calls:
                    is_healthy = await p.check_health()
            finally:
                # Health checks are paid provider calls; record them before any notification work.
                await persist_ai_calls(self.session, ai_calls)
            msg = (
                f"{provider.provider_name.capitalize()} connection verified successfully."
                if is_healthy
                else f"Health check failed for {provider.provider_name}. Verify API key and network access."
            )

            # Dispatch notification if AI health check failed
            if not is_healthy and provider.organization_id:
                try:
                    from app.services.notification_service import NotificationService

                    notif_svc = NotificationService(self.session)
                    event_type = "ai.provider_failed"
                    lower_msg = msg.lower()
                    if "quota" in lower_msg:
                        event_type = "ai.quota_exceeded"
                    elif "rate" in lower_msg:
                        event_type = "ai.rate_limited"

                    await notif_svc.notify_organization_members(
                        organization_id=provider.organization_id,
                        event_type=event_type,
                        category="ai",
                        severity="high",
                        title=f"AI Provider Issue: {provider.provider_name}",
                        message=f"{provider.provider_name.capitalize()} ({provider.model_name}): {msg}",
                        source_module="ai_engine",
                        idempotency_key_prefix=f"ai_health_{provider.id}",
                    )
                except Exception as notif_err:
                    from app.core.logging import logger

                    logger.warning("Failed to dispatch AI health check failure notification: %s", notif_err)

            return {
                "id": provider.id,
                "provider_name": provider.provider_name,
                "model_name": provider.model_name,
                "healthy": is_healthy,
                "message": msg,
            }
        except Exception as e:
            err_msg = str(e)
            if provider.organization_id:
                try:
                    from app.services.notification_service import NotificationService

                    notif_svc = NotificationService(self.session)
                    event_type = "ai.provider_failed"
                    lower_err = err_msg.lower()
                    if "quota" in lower_err:
                        event_type = "ai.quota_exceeded"
                    elif "rate" in lower_err:
                        event_type = "ai.rate_limited"

                    await notif_svc.notify_organization_members(
                        organization_id=provider.organization_id,
                        event_type=event_type,
                        category="ai",
                        severity="high",
                        title=f"AI Provider Failure: {provider.provider_name}",
                        message=f"{provider.provider_name.capitalize()} error: {err_msg}",
                        source_module="ai_engine",
                        idempotency_key_prefix=f"ai_err_{provider.id}",
                    )
                except Exception as notif_err:
                    from app.core.logging import logger

                    logger.warning("Failed to dispatch AI exception notification: %s", notif_err)

            return {
                "id": provider.id,
                "provider_name": provider.provider_name,
                "model_name": provider.model_name,
                "healthy": False,
                "message": f"Connection check failed: {err_msg}",
            }
