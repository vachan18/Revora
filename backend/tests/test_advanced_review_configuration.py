"""Unit and Integration Tests for Advanced Repository Review Configuration (Phase 7.5)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.organization import Organization
from app.models.repository import Repository
from app.models.review_configuration import ReviewConfiguration
from app.schemas.settings import ReviewConfigurationUpdate
from app.services.settings_service import SettingsService


@pytest.mark.asyncio
async def test_review_configuration_update_and_retrieval(db_session: AsyncSession):
    org = Organization(name="ConfigOrg", slug="config-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="config-repo",
        full_name="ConfigOrg/config-repo",
        owner_login="ConfigOrg",
        default_branch="main",
        github_repo_id=121212,
    )
    db_session.add(repo)
    await db_session.commit()

    service = SettingsService(db_session)

    # 1. Get default config
    cfg = await service.get_repo_config(repo.id)
    assert cfg.repository_id == repo.id
    assert cfg.strictness_level == "balanced"
    assert "security" in cfg.enabled_categories

    # 2. Update with advanced Phase 7 settings
    update_data = ReviewConfigurationUpdate(
        auto_review_enabled=True,
        publish_comments_enabled=True,
        strictness_level="strict",
        enabled_categories="security,bug",
        min_severity_to_comment="high",
        ignore_paths="tests/**,docs/**,*.min.js",
        ai_providers="gemini,mock",
        language_rules='{"python": {"ban_eval": true}}',
    )
    updated = await service.update_repo_config(repo.id, update_data)
    assert updated.strictness_level == "strict"
    assert updated.enabled_categories == "security,bug"
    assert updated.min_severity_to_comment == "high"
    assert updated.ignore_paths == "tests/**,docs/**,*.min.js"
    assert updated.ai_providers == "gemini,mock"
    assert 'ban_eval' in updated.language_rules
