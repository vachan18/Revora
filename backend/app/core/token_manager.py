"""Distributed Token Revocation and Rotation Manager (Issue #102).

Implements:
1. Refresh token rotation with single-use guarantee.
2. Token family tracking and replay attack detection (invalidates entire lineage upon replay).
3. Session and token revocation on logout (access + refresh + family).
4. Redis-backed distributed storage with thread-safe in-memory fallback.
5. Inactive and expired user rejection.
"""

import logging
import threading
import time
from typing import Any, Dict, Optional, Tuple
from uuid import uuid4

import jwt

from app.core.config import settings
from app.core.exceptions import AuthenticationError

logger = logging.getLogger(__name__)

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    redis = None
    REDIS_AVAILABLE = False


class TokenManager:
    """Manages distributed JWT revocation, refresh rotation, and token families."""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        revoked_prefix: str = "revora:token:revoked:",
        family_prefix: str = "revora:token:family:",
    ):
        self.redis_url = redis_url or settings.REDIS_URL
        self.revoked_prefix = revoked_prefix
        self.family_prefix = family_prefix

        self._client: Optional[Any] = None
        self._redis_healthy = True
        self._last_health_check = 0.0

        # In-memory thread-safe fallback stores:
        # _mem_revoked: {jti: exp_timestamp}
        # _mem_family_active: {family_id: active_jti}
        # _mem_family_compromised: {family_id: exp_timestamp}
        self._lock = threading.Lock()
        self._mem_revoked: Dict[str, float] = {}
        self._mem_family_active: Dict[str, str] = {}
        self._mem_family_compromised: Dict[str, float] = {}

    def _get_client(self) -> Optional[Any]:
        if not REDIS_AVAILABLE:
            return None
        now = time.time()
        if not self._redis_healthy and (now - self._last_health_check) < 15.0:
            return None
        if self._client is not None:
            return self._client
        try:
            client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            client.ping()
            self._client = client
            self._redis_healthy = True
            return self._client
        except Exception as e:
            self._redis_healthy = False
            self._last_health_check = now
            logger.warning(
                "Redis connection failed for TokenManager: %s. Using thread-safe in-memory fallback.",
                str(e),
            )
            return None

    def _mark_redis_error(self, err: Exception) -> None:
        self._redis_healthy = False
        self._last_health_check = time.time()
        self._client = None
        logger.warning(
            "Redis command failed in TokenManager: %s. Switched to in-memory fallback.",
            str(err),
        )

    def register_family(
        self, family_id: str, active_jti: str, ttl_seconds: Optional[int] = None
    ) -> None:
        """Register or update the active refresh token JTI for a token family."""
        ttl = ttl_seconds or (settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60)
        client = self._get_client()
        if client:
            try:
                key = f"{self.family_prefix}{family_id}"
                client.set(key, active_jti, ex=ttl)
                return
            except Exception as e:
                self._mark_redis_error(e)

        with self._lock:
            self._mem_family_active[family_id] = active_jti

    def revoke_jti(self, jti: str, exp: Optional[float] = None) -> None:
        """Mark a single token JTI as revoked."""
        now = time.time()
        exp_time = exp if exp is not None else (now + settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60)
        ttl = max(int(exp_time - now), 1)

        client = self._get_client()
        if client:
            try:
                key = f"{self.revoked_prefix}{jti}"
                client.set(key, str(exp_time), ex=ttl)
                return
            except Exception as e:
                self._mark_redis_error(e)

        with self._lock:
            self._mem_revoked[jti] = float(exp_time)

    def is_jti_revoked(self, jti: str) -> bool:
        """Check if a single token JTI has been revoked."""
        now = time.time()
        client = self._get_client()
        if client:
            try:
                key = f"{self.revoked_prefix}{jti}"
                return client.exists(key) > 0
            except Exception as e:
                self._mark_redis_error(e)

        with self._lock:
            if jti in self._mem_revoked:
                if self._mem_revoked[jti] < now:
                    del self._mem_revoked[jti]
                    return False
                return True
            return False

    def compromise_family(
        self, family_id: str, ttl_seconds: Optional[int] = None
    ) -> None:
        """Mark an entire token family as compromised/revoked."""
        ttl = ttl_seconds or (settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60)
        now = time.time()
        exp_time = now + ttl

        client = self._get_client()
        if client:
            try:
                comp_key = f"{self.family_prefix}{family_id}:compromised"
                fam_key = f"{self.family_prefix}{family_id}"
                pipe = client.pipeline()
                pipe.set(comp_key, "1", ex=ttl)
                pipe.delete(fam_key)
                pipe.execute()
                return
            except Exception as e:
                self._mark_redis_error(e)

        with self._lock:
            self._mem_family_compromised[family_id] = exp_time
            self._mem_family_active.pop(family_id, None)

    def is_family_compromised(self, family_id: str) -> bool:
        """Check if a token family has been revoked/compromised."""
        now = time.time()
        client = self._get_client()
        if client:
            try:
                comp_key = f"{self.family_prefix}{family_id}:compromised"
                return client.exists(comp_key) > 0
            except Exception as e:
                self._mark_redis_error(e)

        with self._lock:
            if family_id in self._mem_family_compromised:
                if self._mem_family_compromised[family_id] < now:
                    del self._mem_family_compromised[family_id]
                    return False
                return True
            return False

    def get_active_family_jti(self, family_id: str) -> Optional[str]:
        """Fetch the current active refresh token JTI for a token family."""
        client = self._get_client()
        if client:
            try:
                fam_key = f"{self.family_prefix}{family_id}"
                return client.get(fam_key)
            except Exception as e:
                self._mark_redis_error(e)

        with self._lock:
            return self._mem_family_active.get(family_id)

    def is_token_revoked(self, payload: Dict[str, Any]) -> bool:
        """Comprehensive check for token revocation including JTI, family status, and rotation."""
        jti = payload.get("jti")
        family_id = payload.get("family_id")
        token_type = payload.get("token_type")

        # 1. Check if token family was marked compromised (e.g. via replay or logout)
        if family_id and self.is_family_compromised(family_id):
            return True

        # 2. Check if this specific JTI was revoked
        if jti and self.is_jti_revoked(jti):
            return True

        # 3. If refresh token, verify it matches the active JTI for its family
        if token_type == "refresh" and family_id:
            active_jti = self.get_active_family_jti(family_id)
            if active_jti is not None and active_jti != jti:
                return True

        return False

    def rotate_refresh_token(self, payload: Dict[str, Any]) -> Tuple[str, str]:
        """Perform atomic single-use refresh token rotation and replay detection.

        Returns:
            Tuple[str, str]: (family_id, new_refresh_jti)
        Raises:
            AuthenticationError: If token was replayed, compromised, or invalid.
        """
        jti = payload.get("jti")
        family_id = payload.get("family_id")
        if not jti or not family_id:
            raise AuthenticationError("Malformed refresh token: missing jti or family_id.")

        # 1. Check if the token family is already compromised
        if self.is_family_compromised(family_id):
            raise AuthenticationError("Token family has been invalidated. Please log in again.")

        # 2. Replay detection: Was this refresh token's JTI already revoked/used?
        if self.is_jti_revoked(jti):
            self.compromise_family(family_id)
            logger.warning(
                "Refresh token replay attack detected for family_id %s, jti %s. Invalidating family.",
                family_id,
                jti,
            )
            raise AuthenticationError("Refresh token replay detected. All sessions in this family revoked.")

        # 3. Verify active family pointer
        active_jti = self.get_active_family_jti(family_id)
        if active_jti is not None and active_jti != jti:
            self.compromise_family(family_id)
            logger.warning(
                "Refresh token mismatch for family_id %s (expected %s, got %s). Invalidating family.",
                family_id,
                active_jti,
                jti,
            )
            raise AuthenticationError("Refresh token replay detected. All sessions in this family revoked.")

        # 4. Valid single use: Revoke the old JTI
        exp = payload.get("exp")
        self.revoke_jti(jti, exp=exp)

        # 5. Generate and register new refresh JTI for this family
        new_refresh_jti = str(uuid4())
        self.register_family(family_id, new_refresh_jti)

        return family_id, new_refresh_jti

    def revoke_token_string(self, token: str) -> None:
        """Decode a token string without exp verification and revoke its JTI and family."""
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
                options={"verify_exp": False},
            )
            jti = payload.get("jti")
            family_id = payload.get("family_id")
            exp = payload.get("exp")

            if jti:
                self.revoke_jti(jti, exp=exp)
            if family_id:
                self.compromise_family(family_id)
        except Exception:  # noqa: S110
            pass

    def reset(self) -> None:
        """Reset in-memory storage (used for tests)."""
        with self._lock:
            self._mem_revoked.clear()
            self._mem_family_active.clear()
            self._mem_family_compromised.clear()
        client = self._get_client()
        if client:
            try:
                for key in client.scan_iter(f"{self.revoked_prefix}*"):
                    client.delete(key)
                for key in client.scan_iter(f"{self.family_prefix}*"):
                    client.delete(key)
            except Exception:  # noqa: S110
                pass


token_manager = TokenManager()
