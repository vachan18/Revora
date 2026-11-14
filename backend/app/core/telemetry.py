"""OpenTelemetry Integration Hooks for Observability and Trace Instrumentation."""

from typing import Any, Dict

from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import logger


class TelemetryManager:
    """Manages OpenTelemetry tracing, metrics, and hooks."""

    def __init__(self):
        self._initialized = False

    def setup(self, app: FastAPI) -> None:
        """Initialize OpenTelemetry instrumentation if enabled in configuration."""
        if not settings.OTEL_ENABLED:
            logger.info("OpenTelemetry instrumentation is disabled (OTEL_ENABLED=False).")
            return

        try:
            from opentelemetry import trace
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider

            resource = Resource.create({"service.name": settings.OTEL_SERVICE_NAME})
            provider = TracerProvider(resource=resource)
            trace.set_tracer_provider(provider)

            FastAPIInstrumentor.instrument_app(app)
            self._initialized = True
            logger.info(f"OpenTelemetry initialized for service: {settings.OTEL_SERVICE_NAME}")
        except ImportError:
            logger.warning(
                "OpenTelemetry SDK not installed. Skipping trace instrumentation."
            )
        except Exception as e:
            logger.error(f"Failed to initialize OpenTelemetry: {e}")

    def get_status(self) -> Dict[str, Any]:
        return {
            "enabled": settings.OTEL_ENABLED,
            "service_name": settings.OTEL_SERVICE_NAME,
            "active": self._initialized,
        }


telemetry_manager = TelemetryManager()
