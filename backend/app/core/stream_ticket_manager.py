"""One-time Stream Ticket Manager for Server-Sent Events (Issue #107).

Implements:
1. Generation of short-lived (default 60s), single-use stream tickets bound to user and review_id.
2. Atomic consumption on first use (preventing ticket replay attacks).
3. Cross-review authorization validation (preventing ticket hijacking across reviews).
4. Distributed Redis storage with thread-safe in-memory fallback.
"""

import json
import logging
import secrets
import threading
import time
from typing import Any, Dict, Optional, Tuple

from app.core.config import settings
from app.core.exceptions import AuthenticationError, PermissionDeniedError

logger = logging.getLogger(__name__)

try:
    import redis

    REDIS_AVAILABLE = True
except ImportError:
    redis = None
    REDIS_AVAILABLE = False

# Atomic Lua script for Redis single-use ticket consumption
_LUA_GET_AND_DEL = """
local val = redis.call('get', KEYS[1])
if val then
    redis.call('del', KEYS[1])
end
return val
"""


class StreamTicketManager:
    """Manages short-lived, single-use, review-scoped stream tickets for SSE."""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        ticket_prefix: str = "revora:stream_ticket:",
        default_ttl: int = 60,
    ):
        self.redis_url = redis_url or settings.REDIS_URL
        self.ticket_prefix = ticket_prefix
        self.default_ttl = default_ttl

        self._client: Optional[Any] = None
        self._redis_healthy = True
        self._last_health_check = 0.0

        # In-memory thread-safe fallback store:
        # _mem_tickets: {ticket: (payload_dict, expires_at_timestamp)}
        self._lock = threading.Lock()
        self._mem_tickets: Dict[str, Tuple[Dict[str, Any], float]] = {}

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
                "Redis connection failed for StreamTicketManager: %s. Using in-memory fallback.",
                str(e),
            )
            return None

    def _mark_redis_error(self, err: Exception) -> None:
        self._redis_healthy = False
        self._last_health_check = time.time()
        self._client = None
        logger.warning(
            "Redis command failed in StreamTicketManager: %s. Switched to in-memory fallback.",
            str(err),
        )

    def _prune_expired_mem_tickets(self, now: float) -> None:
        expired_keys = [k for k, (_, exp) in self._mem_tickets.items() if now > exp]
        for k in expired_keys:
            self._mem_tickets.pop(k, None)

    def create_stream_ticket(
        self,
        user_id: str,
        review_id: str,
        organization_id: Optional[str] = None,
        role: str = "member",
        email: str = "",
        ttl_seconds: Optional[int] = None,
    ) -> str:
        """Create a cryptographically random, short-lived, single-use stream ticket."""
        ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl
        ticket = f"st_{secrets.token_urlsafe(32)}"
        now = time.time()
        expires_at = now + ttl

        payload = {
            "user_id": user_id,
            "review_id": review_id,
            "organization_id": organization_id,
            "role": role,
            "email": email,
            "created_at": now,
            "expires_at": expires_at,
        }

        client = self._get_client()
        if client:
            try:
                redis_key = f"{self.ticket_prefix}{ticket}"
                client.setex(redis_key, ttl, json.dumps(payload))
                return ticket
            except Exception as e:
                self._mark_redis_error(e)

        # In-memory fallback
        with self._lock:
            self._prune_expired_mem_tickets(now)
            self._mem_tickets[ticket] = (payload, expires_at)
        return ticket

    def consume_stream_ticket(self, ticket: str, expected_review_id: str) -> Dict[str, Any]:
        """Atomically validate and consume a stream ticket.

        Single-use guarantee: The ticket is immediately deleted upon consumption.
        Raises:
            AuthenticationError: If the ticket is invalid, expired, or already used.
            PermissionDeniedError: If the ticket belongs to a different review.
        """
        if not ticket or not isinstance(ticket, str):
            raise AuthenticationError("Stream ticket is invalid, expired, or already used.")

        now = time.time()
        payload_dict: Optional[Dict[str, Any]] = None

        client = self._get_client()
        if client:
            try:
                redis_key = f"{self.ticket_prefix}{ticket}"
                # Atomic GET and DEL via Lua script
                raw_val = client.eval(_LUA_GET_AND_DEL, 1, redis_key)
                if raw_val:
                    payload_dict = json.loads(raw_val)
            except Exception as e:
                self._mark_redis_error(e)

        if payload_dict is None:
            # Check in-memory store
            with self._lock:
                self._prune_expired_mem_tickets(now)
                entry = self._mem_tickets.pop(ticket, None)
                if entry:
                    data, exp = entry
                    if now <= exp:
                        payload_dict = data

        if not payload_dict:
            raise AuthenticationError("Stream ticket is invalid, expired, or already used.")

        # Check expiration
        if now > payload_dict.get("expires_at", 0):
            raise AuthenticationError("Stream ticket is invalid, expired, or already used.")

        # Verify strict binding to review_id (Cross-review reuse protection)
        bound_review_id = str(payload_dict.get("review_id", ""))
        if bound_review_id != str(expected_review_id):
            logger.warning(
                "Security alert: Stream ticket reuse attempt across reviews. Bound: %s, Requested: %s, User: %s",
                bound_review_id,
                expected_review_id,
                payload_dict.get("user_id"),
            )
            raise PermissionDeniedError("Stream ticket is not authorized for this review.")

        return payload_dict

    def clear(self) -> None:
        """Clear all in-memory tickets (primarily for testing)."""
        with self._lock:
            self._mem_tickets.clear()


# Global singleton instance
stream_ticket_manager = StreamTicketManager()
