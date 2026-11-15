"""Incremental PR Context Caching and Differential AST Analysis (Issue #60)."""

import hashlib
import json
import time
from typing import Any, Dict, List, Optional, Set

from app.core.config import settings
from app.core.logging import logger
from app.review_engine.repo_intelligence.schemas import (
    CodingConvention,
    FrameworkDetection,
    RelatedSymbol,
    RepositoryIntelligence,
)

DEFAULT_CACHE_TTL_SECONDS = 86400  # 24 Hours


class ContextCacheManager:
    """Manages Redis and in-memory caching for PR repository context graphs and AST summaries."""

    _in_memory_cache: Dict[str, Dict[str, Any]] = {}
    _in_memory_timestamps: Dict[str, float] = {}

    def __init__(self, ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS):
        self.ttl = ttl_seconds
        self._redis_client = None

    async def _get_redis(self):
        if self._redis_client is not None:
            return self._redis_client
        try:
            import redis.asyncio as aioredis
            self._redis_client = aioredis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_timeout=2.0,
            )
            # Ping test
            await self._redis_client.ping()
            return self._redis_client
        except Exception as exc:
            logger.debug(f"Redis not available for PR context cache, using in-memory store: {exc}")
            self._redis_client = False
            return None

    @staticmethod
    def build_cache_key(repository_id: str, pr_number: int) -> str:
        """Construct secure, isolated PR-scoped cache key."""
        clean_repo = str(repository_id).replace(":", "_")
        return f"repo:{clean_repo}:pr:{pr_number}:context"

    async def get_cached_context(
        self,
        repository_id: str,
        pr_number: int,
    ) -> Optional[RepositoryIntelligence]:
        """Retrieve cached RepositoryIntelligence if present and unexpired."""
        key = self.build_cache_key(repository_id, pr_number)

        # 1. Try Redis
        redis = await self._get_redis()
        if redis:
            try:
                raw_data = await redis.get(key)
                if raw_data:
                    return self._deserialize_context(raw_data)
            except Exception as e:
                logger.warning(f"Error reading PR context from Redis ({key}): {e}")

        # 2. In-memory fallback
        if key in self._in_memory_cache:
            ts = self._in_memory_timestamps.get(key, 0.0)
            if (time.time() - ts) < self.ttl:
                data = self._in_memory_cache[key]
                return self._deserialize_dict(data)
            else:
                del self._in_memory_cache[key]
                self._in_memory_timestamps.pop(key, None)

        return None

    async def store_cached_context(
        self,
        repository_id: str,
        pr_number: int,
        context: RepositoryIntelligence,
    ) -> None:
        """Store RepositoryIntelligence graph in cache with 24-hour TTL."""
        key = self.build_cache_key(repository_id, pr_number)
        serialized_dict = self._serialize_context_dict(context)
        serialized_json = json.dumps(serialized_dict)

        # 1. Try Redis
        redis = await self._get_redis()
        if redis:
            try:
                await redis.setex(key, self.ttl, serialized_json)
                return
            except Exception as e:
                logger.warning(f"Error storing PR context in Redis ({key}): {e}")

        # 2. In-memory fallback
        self._in_memory_cache[key] = serialized_dict
        self._in_memory_timestamps[key] = time.time()

    async def invalidate_cache(self, repository_id: str, pr_number: int) -> None:
        """Evict cached PR context upon merge, close, or explicit re-analysis."""
        key = self.build_cache_key(repository_id, pr_number)

        redis = await self._get_redis()
        if redis:
            try:
                await redis.delete(key)
            except Exception as e:
                logger.warning(f"Error deleting PR context from Redis ({key}): {e}")

        self._in_memory_cache.pop(key, None)
        self._in_memory_timestamps.pop(key, None)

    @classmethod
    def clear_all_in_memory(cls) -> None:
        cls._in_memory_cache.clear()
        cls._in_memory_timestamps.clear()

    # Serialization helpers
    @staticmethod
    def _serialize_context_dict(context: RepositoryIntelligence) -> Dict[str, Any]:
        return {
            "root_path": context.root_path,
            "primary_languages": list(context.primary_languages),
            "top_directories": list(context.top_directories),
            "detected_frameworks": [
                {
                    "name": f.name,
                    "category": f.category,
                    "version": f.version,
                    "manifest_source": f.manifest_source,
                }
                for f in context.detected_frameworks
            ],
            "key_dependencies": list(context.key_dependencies),
            "conventions": [
                {
                    "tool": c.tool,
                    "config_file": c.config_file,
                    "key_rules": list(c.key_rules),
                }
                for c in context.conventions
            ],
            "related_symbols": [
                {
                    "file_path": s.file_path,
                    "symbol_name": s.symbol_name,
                    "symbol_type": s.symbol_type,
                    "signature": s.signature,
                }
                for s in context.related_symbols
            ],
            "token_budget_used": context.token_budget_used,
            "is_bounded": context.is_bounded,
        }

    @classmethod
    def _deserialize_dict(cls, data: Dict[str, Any]) -> RepositoryIntelligence:
        return RepositoryIntelligence(
            root_path=data.get("root_path", ""),
            primary_languages=data.get("primary_languages", []),
            top_directories=data.get("top_directories", []),
            detected_frameworks=[FrameworkDetection(**f) for f in data.get("detected_frameworks", [])],
            key_dependencies=data.get("key_dependencies", []),
            conventions=[CodingConvention(**c) for c in data.get("conventions", [])],
            related_symbols=[RelatedSymbol(**s) for s in data.get("related_symbols", [])],
            token_budget_used=data.get("token_budget_used", 0),
            is_bounded=data.get("is_bounded", True),
        )

    @classmethod
    def _deserialize_context(cls, raw_json: str) -> RepositoryIntelligence:
        data = json.loads(raw_json)
        return cls._deserialize_dict(data)
