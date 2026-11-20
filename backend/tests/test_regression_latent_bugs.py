"""Regression tests for latent runtime defects surfaced by static type checking (#185)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, RevoraException
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.mock_provider import MockAIProvider
from app.services.organization_service import OrganizationService
from app.services.test_suggestion_service import TestSuggestionService

SAFE_DIFF = """diff --git a/app/util.py b/app/util.py
--- a/app/util.py
+++ b/app/util.py
@@ -1,2 +1,3 @@
 def add(a, b):
-    return a + b
+    return int(a) + int(b)
"""


@pytest.mark.asyncio
async def test_pipeline_failover_prepends_warning_to_summary():
    """Failover used to crash: ReviewSummary has no `overview_markdown` field."""
    pipeline = ReviewPipeline(provider=MockAIProvider())

    async def fake_review(_files):
        pipeline.orchestrator.last_execution_metadata = {
            "fallback_occurred": True,
            "fallback_chain": ["primary", "secondary"],
        }
        return []

    pipeline.orchestrator.execute_unified_review = fake_review  # type: ignore[method-assign]

    result = await pipeline.run(diff_text=SAFE_DIFF, commit_sha="failover1")

    assert result.summary.summary_markdown.startswith("> [!WARNING]")
    assert "primary -> secondary" in result.summary.summary_markdown


@pytest.mark.asyncio
async def test_accept_invitation_with_unknown_token_is_404_not_type_error(db_session: AsyncSession):
    """NotFoundError was raised without its required `identifier`, yielding a TypeError (500)."""
    service = OrganizationService(db_session)

    with pytest.raises(NotFoundError) as exc:
        await service.accept_invitation(token="does-not-exist", user_id="user-1")

    assert exc.value.status_code == 404
    assert "does-not-exist" not in str(exc.value.message)


@pytest.mark.asyncio
async def test_get_test_by_id_raises_404_for_unknown_suggestion(db_session: AsyncSession):
    """The review endpoint called `get_test_by_id`, which did not exist (AttributeError -> 500)."""
    service = TestSuggestionService(session=db_session)

    with pytest.raises(RevoraException) as exc:
        await service.get_test_by_id("missing-id")

    assert exc.value.status_code == 404
