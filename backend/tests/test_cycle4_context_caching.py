"""Tests for Issue #60: Incremental PR Context Caching & Differential AST Analysis."""

import pytest

from app.review_engine.repo_intelligence.analyzer import RepoIntelligenceAnalyzer
from app.review_engine.repo_intelligence.context_cache import ContextCacheManager
from app.review_engine.repo_intelligence.schemas import (
    FrameworkDetection,
    RelatedSymbol,
    RepositoryIntelligence,
)


@pytest.mark.asyncio
async def test_context_cache_storage_and_retrieval():
    """Verify storing and retrieving PR context from cache with PR-scoped isolation."""
    cache = ContextCacheManager(ttl_seconds=3600)
    cache.clear_all_in_memory()

    intel = RepositoryIntelligence(
        root_path="/app",
        primary_languages=["Python"],
        top_directories=["app", "tests"],
        detected_frameworks=[
            FrameworkDetection(name="fastapi", category="backend", version=None, manifest_source="pyproject.toml")
        ],
        key_dependencies=["fastapi", "sqlalchemy"],
        conventions=[],
        related_symbols=[
            RelatedSymbol(file_path="app/main.py", symbol_name="app", symbol_type="function", signature="app()")
        ],
        token_budget_used=120,
    )

    await cache.store_cached_context(repository_id="repo-1", pr_number=42, context=intel)

    # Context retrieval for same PR
    retrieved = await cache.get_cached_context(repository_id="repo-1", pr_number=42)
    assert retrieved is not None
    assert retrieved.primary_languages == ["Python"]
    assert retrieved.top_directories == ["app", "tests"]
    assert len(retrieved.detected_frameworks) == 1
    assert retrieved.detected_frameworks[0].name == "fastapi"

    # Verify zero cache poisoning across different PR or repo
    other_pr = await cache.get_cached_context(repository_id="repo-1", pr_number=43)
    assert other_pr is None

    other_repo = await cache.get_cached_context(repository_id="repo-2", pr_number=42)
    assert other_repo is None

    # Invalidation on PR merge/close
    await cache.invalidate_cache(repository_id="repo-1", pr_number=42)
    after_invalidation = await cache.get_cached_context(repository_id="repo-1", pr_number=42)
    assert after_invalidation is None


@pytest.mark.asyncio
async def test_differential_ast_analysis_on_synchronize():
    """Verify incremental push re-review reuses cached base and computes differential AST."""
    cache = ContextCacheManager()
    cache.clear_all_in_memory()

    virtual_files = {
        "app/utils.py": "def original_helper(): pass\n",
        "pyproject.toml": '[project]\ndependencies = ["fastapi"]\n',
    }

    # Initial analysis
    intel1 = await RepoIntelligenceAnalyzer.analyze_repository_with_cache(
        root_path=".",
        changed_files=["app/utils.py"],
        file_contents=virtual_files,
        repository_id="repo-abc",
        pr_number=10,
        is_synchronize=False,
        cache_manager=cache,
    )
    assert len(intel1.related_symbols) >= 1

    # Developer pushes new commit updating another file
    updated_files = {
        **virtual_files,
        "app/api.py": "def new_endpoint(): return True\n",
    }

    intel2 = await RepoIntelligenceAnalyzer.analyze_repository_with_cache(
        root_path=".",
        changed_files=["app/api.py"],
        file_contents=updated_files,
        repository_id="repo-abc",
        pr_number=10,
        is_synchronize=True,
        cache_manager=cache,
    )

    # Base framework and languages should be preserved
    assert intel2.primary_languages == intel1.primary_languages
    # Differential symbol extracted
    assert any(s.symbol_name == "new_endpoint" for s in intel2.related_symbols)
