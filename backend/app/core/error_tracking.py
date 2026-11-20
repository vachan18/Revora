"""Opt-in error tracking (Sentry) and per-request correlation IDs.

Error tracking is disabled unless ``SENTRY_DSN`` is configured. Personal data, request bodies and cookies are
never sent, and the Authorization header is stripped before an event leaves the process.
"""

import re
import uuid
from contextvars import ContextVar
from typing import Any, Dict, Optional

from app.core.config import settings
from app.core.logging import logger

REQUEST_ID_HEADER = "X-Request-ID"
_request_id: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
# Accept only short, log-safe client-supplied IDs; anything else is replaced to prevent log/header injection.
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_SENSITIVE_HEADERS = {"authorization", "cookie", "set-cookie", "x-api-key", "x-hub-signature-256"}

_initialized = False


def resolve_request_id(incoming: Optional[str]) -> str:
    """Return the client's request ID if it is well formed, otherwise a fresh UUID."""
    if incoming and _SAFE_REQUEST_ID.match(incoming):
        return incoming
    return uuid.uuid4().hex


def set_request_id(value: Optional[str]) -> None:
    _request_id.set(value)
    if value and _initialized:
        import sentry_sdk

        sentry_sdk.set_tag("request_id", value)


def get_request_id() -> Optional[str]:
    return _request_id.get()


def _scrub_event(event: Dict[str, Any], _hint: Dict[str, Any]) -> Dict[str, Any]:
    request = event.get("request")
    if isinstance(request, dict):
        headers = request.get("headers")
        if isinstance(headers, dict):
            request["headers"] = {
                k: ("[Filtered]" if k.lower() in _SENSITIVE_HEADERS else v) for k, v in headers.items()
            }
        request.pop("cookies", None)
        request.pop("data", None)
    return event


def init_error_tracking(component: str) -> bool:
    """Initialize Sentry for ``component`` ("api" or "worker"). Returns True when active."""
    global _initialized
    if _initialized:
        return True
    if not settings.SENTRY_DSN:
        logger.info("Error tracking is disabled (SENTRY_DSN not set).")
        return False

    try:
        import sentry_sdk

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.ENVIRONMENT,
            release=settings.SENTRY_RELEASE,
            traces_sample_rate=min(max(settings.SENTRY_TRACES_SAMPLE_RATE, 0.0), 1.0),
            send_default_pii=False,
            max_request_body_size="never",
            before_send=_scrub_event,  # type: ignore[arg-type]
        )
        sentry_sdk.set_tag("component", component)
    except Exception as exc:  # error tracking must never prevent the service from starting
        logger.error(f"Failed to initialize error tracking: {exc}")
        return False

    _initialized = True
    logger.info(f"Error tracking initialized for component: {component}")
    return True
