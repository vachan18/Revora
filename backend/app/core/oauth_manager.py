"""Distributed OAuth State and Credential Handoff Manager (Issue #101).

Implements:
1. Distributed, replica-aware OAuth CSRF state persistence with Redis backend.
2. Graceful thread-safe in-memory fallback when Redis is absent or unreachable.
3. Cryptographic binding of OAuth state to client browser session nonce.
4. Single-use atomic consumption of OAuth state (anti-replay defense).
5. Secure short-lived credential handoff protocol (removes JWTs from URL parameters).
"""

import hashlib
import json
import logging
import secrets
import threading
import time
from typing import Any, Dict, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    redis = None
    REDIS_AVAILABLE = False

OAUTH_STATE_TTL_SECONDS = 600       # 10 minutes
OAUTH_HANDOFF_TTL_SECONDS = 60      # 60 seconds

LUA_GET_AND_DEL = """
local val = redis.call('GET', KEYS[1])
if val then
    redis.call('DEL', KEYS[1])
end
return val
"""


class OAuthStateManager:
    """Distributed Redis-backed OAuth State and Credential Handoff Manager with fallback."""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        state_prefix: str = "revora:oauth:state:",
        handoff_prefix: str = "revora:oauth:handoff:",
    ):
        self.redis_url = redis_url or settings.REDIS_URL
        self.state_prefix = state_prefix
        self.handoff_prefix = handoff_prefix

        self._client: Optional[Any] = None
        self._script_sha: Optional[str] = None
        self._redis_healthy = True
        self._last_health_check = 0.0

        # In-memory thread-safe fallback stores: {key: {"data": ..., "expires_at": ...}}
        self._fallback_states: Dict[str, Dict[str, Any]] = {}
        self._fallback_handoffs: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def _get_client(self) -> Optional[Any]:
        if not REDIS_AVAILABLE:
            return None

        now = time.time()
        if not self._redis_healthy and (now - self._last_health_check < 10.0):
            return None

        if self._client is None:
            try:
                self._client = redis.Redis.from_url(
                    self.redis_url,
                    socket_connect_timeout=0.2,
                    socket_timeout=0.2,
                    decode_responses=True,
                )
                self._client.ping()
                self._script_sha = self._client.script_load(LUA_GET_AND_DEL)
                self._redis_healthy = True
            except Exception as e:
                logger.warning("Redis unavailable for OAuth state manager, falling back to local memory: %s", e)
                self._redis_healthy = False
                self._last_health_check = now
                self._client = None
                return None

        return self._client

    def _cleanup_fallback(self) -> None:
        """Prune expired in-memory keys."""
        now = time.time()
        with self._lock:
            for store in (self._fallback_states, self._fallback_handoffs):
                expired = [k for k, v in store.items() if v.get("expires_at", 0) <= now]
                for k in expired:
                    store.pop(k, None)

    @staticmethod
    def generate_session_nonce() -> str:
        """Generate a random 32-byte cryptographic session nonce for cookie binding."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_nonce(nonce: str) -> str:
        """Compute SHA-256 hex digest of a session nonce."""
        return hashlib.sha256(nonce.encode("utf-8")).hexdigest()

    def create_state(self, session_nonce: Optional[str] = None) -> str:
        """Generate a cryptographically secure OAuth state and bind it to a session nonce."""
        state = secrets.token_urlsafe(32)
        payload = {
            "nonce_hash": self.hash_nonce(session_nonce) if session_nonce else None,
            "created_at": time.time(),
        }
        serialized = json.dumps(payload)

        client = self._get_client()
        if client:
            try:
                key = f"{self.state_prefix}{state}"
                client.set(key, serialized, ex=OAUTH_STATE_TTL_SECONDS)
                return state
            except Exception as e:
                logger.warning("Redis set failed for OAuth state, using in-memory fallback: %s", e)
                self._redis_healthy = False
                self._last_health_check = time.time()

        self._cleanup_fallback()
        with self._lock:
            self._fallback_states[state] = {
                "data": payload,
                "expires_at": time.time() + OAUTH_STATE_TTL_SECONDS,
            }
        return state

    def verify_and_consume_state(self, state: Optional[str], session_nonce: Optional[str] = None) -> bool:
        """Atomically verify and consume an OAuth state parameter.

        Returns True only if state exists, has not expired, has not been replayed,
        and matches the bound session nonce (if bound).
        """
        if not state:
            return False

        now = time.time()
        payload: Optional[Dict[str, Any]] = None

        client = self._get_client()
        if client:
            try:
                key = f"{self.state_prefix}{state}"
                if self._script_sha:
                    try:
                        raw = client.evalsha(self._script_sha, 1, key)
                    except redis.exceptions.NoScriptError:
                        self._script_sha = client.script_load(LUA_GET_AND_DEL)
                        raw = client.evalsha(self._script_sha, 1, key)
                else:
                    raw = client.eval(LUA_GET_AND_DEL, 1, key)

                if raw:
                    payload = json.loads(raw)
            except Exception as e:
                logger.warning("Redis eval failed for OAuth state, checking fallback: %s", e)
                self._redis_healthy = False
                self._last_health_check = now

        if payload is None:
            self._cleanup_fallback()
            with self._lock:
                entry = self._fallback_states.pop(state, None)
                if entry and entry.get("expires_at", 0) > now:
                    payload = entry.get("data")

        if not payload:
            return False

        # Validate browser session nonce binding if state was generated with a nonce
        bound_nonce_hash = payload.get("nonce_hash")
        if bound_nonce_hash:
            if not session_nonce:
                logger.warning("OAuth CSRF defense rejected state: missing session cookie nonce.")
                return False
            expected_hash = self.hash_nonce(session_nonce)
            if not secrets.compare_digest(bound_nonce_hash, expected_hash):
                logger.warning("OAuth CSRF defense rejected state: session cookie nonce mismatch.")
                return False

        return True

    def create_handoff(self, token_payload: Dict[str, Any]) -> str:
        """Store authenticated tokens under a short-lived single-use handoff code."""
        code = secrets.token_urlsafe(32)
        serialized = json.dumps(token_payload)

        client = self._get_client()
        if client:
            try:
                key = f"{self.handoff_prefix}{code}"
                client.set(key, serialized, ex=OAUTH_HANDOFF_TTL_SECONDS)
                return code
            except Exception as e:
                logger.warning("Redis set failed for OAuth handoff, using in-memory fallback: %s", e)
                self._redis_healthy = False
                self._last_health_check = time.time()

        self._cleanup_fallback()
        with self._lock:
            self._fallback_handoffs[code] = {
                "data": token_payload,
                "expires_at": time.time() + OAUTH_HANDOFF_TTL_SECONDS,
            }
        return code

    def consume_handoff(self, code: Optional[str]) -> Optional[Dict[str, Any]]:
        """Atomically retrieve and delete tokens by handoff code."""
        if not code:
            return None

        now = time.time()
        client = self._get_client()
        if client:
            try:
                key = f"{self.handoff_prefix}{code}"
                if self._script_sha:
                    try:
                        raw = client.evalsha(self._script_sha, 1, key)
                    except redis.exceptions.NoScriptError:
                        self._script_sha = client.script_load(LUA_GET_AND_DEL)
                        raw = client.evalsha(self._script_sha, 1, key)
                else:
                    raw = client.eval(LUA_GET_AND_DEL, 1, key)

                if raw:
                    return json.loads(raw)
            except Exception as e:
                logger.warning("Redis eval failed for OAuth handoff, checking fallback: %s", e)
                self._redis_healthy = False
                self._last_health_check = now

        self._cleanup_fallback()
        with self._lock:
            entry = self._fallback_handoffs.pop(code, None)
            if entry and entry.get("expires_at", 0) > now:
                return entry.get("data")

        return None

    def reset(self) -> None:
        """Clear all in-memory state and handoffs (primarily for automated tests)."""
        with self._lock:
            self._fallback_states.clear()
            self._fallback_handoffs.clear()


# Global Singleton instance
oauth_state_manager = OAuthStateManager()
