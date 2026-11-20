"""In-Memory Notification Stream Pub/Sub Manager (Issue #91, #95).

Handles real-time SSE event dispatching to connected clients with strict user-level
isolation (zero cross-user event leakage) and multi-tab synchronization.
"""

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any, AsyncGenerator, Dict, Optional, Set

logger = logging.getLogger(__name__)


class NotificationStreamManager:
    """Manages active SSE subscriber queues per user."""

    def __init__(self) -> None:
        self._subscribers: Dict[str, Set[asyncio.Queue]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def register_subscriber(self, user_id: str) -> asyncio.Queue:
        """Register a new SSE client subscriber queue for a specific user."""
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        async with self._lock:
            self._subscribers[user_id].add(queue)
            active_count = len(self._subscribers[user_id])
        logger.debug("User %s subscribed to notification stream. Active connections: %d", user_id, active_count)
        return queue

    async def unregister_subscriber(self, user_id: str, queue: asyncio.Queue) -> None:
        """Remove a disconnected SSE subscriber queue."""
        async with self._lock:
            if user_id in self._subscribers:
                self._subscribers[user_id].discard(queue)
                if not self._subscribers[user_id]:
                    del self._subscribers[user_id]
        logger.debug("User %s unsubscribed from notification stream.", user_id)

    async def broadcast_to_user(
        self,
        user_id: str,
        payload: Dict[str, Any],
        event_name: str = "notification",
    ) -> int:
        """Deliver an SSE payload to all active connections for a single user."""
        formatted_event = self._format_sse(event_name, payload)
        delivered_count = 0

        async with self._lock:
            queues = list(self._subscribers.get(user_id, set()))

        for q in queues:
            try:
                q.put_nowait(formatted_event)
                delivered_count += 1
            except asyncio.QueueFull:
                logger.warning("Notification stream queue full for user %s; dropping oldest event", user_id)
                try:
                    q.get_nowait()
                    q.put_nowait(formatted_event)
                    delivered_count += 1
                except Exception:  # noqa: S110
                    pass

        return delivered_count

    def get_active_connection_count(self, user_id: Optional[str] = None) -> int:
        """Return number of active connections overall or for a specific user."""
        if user_id is not None:
            return len(self._subscribers.get(user_id, set()))
        return sum(len(queues) for queues in self._subscribers.values())

    @staticmethod
    def _format_sse(event_name: str, data: Any) -> str:
        """Serialize data to SSE protocol standard."""
        payload_str = json.dumps(data) if not isinstance(data, str) else data
        return f"event: {event_name}\ndata: {payload_str}\n\n"

    async def stream_for_user(
        self,
        user_id: str,
        heartbeat_interval: float = 15.0,
    ) -> AsyncGenerator[str, None]:
        """Yield SSE events and periodic heartbeats for a registered user."""
        queue = await self.register_subscriber(user_id)
        try:
            # Yield initial connection confirmation
            yield self._format_sse("connected", {"status": "connected", "user_id": user_id})

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=heartbeat_interval)
                    yield event
                except asyncio.TimeoutError:
                    # Keep-alive heartbeat ping
                    yield "event: ping\ndata: {}\n\n"
        except asyncio.CancelledError:
            logger.debug("SSE stream generator cancelled for user %s", user_id)
            raise
        finally:
            await self.unregister_subscriber(user_id, queue)


# Global singleton instance
notification_stream_manager = NotificationStreamManager()
