"""Email Provider Factory with Graceful Fallback (Issue #96)."""

import logging
from typing import Optional

from app.core.config import settings
from app.services.email.interface import BaseEmailProvider
from app.services.email.mock_provider import ConsoleEmailProvider, MockEmailProvider
from app.services.email.smtp_provider import SmtpEmailProvider

logger = logging.getLogger("revora.email.factory")

_global_mock_provider: Optional[MockEmailProvider] = None


def get_default_mock_provider() -> MockEmailProvider:
    """Returns singleton mock provider instance for inspection during testing."""
    global _global_mock_provider
    if _global_mock_provider is None:
        _global_mock_provider = MockEmailProvider()
    return _global_mock_provider


def get_email_provider(provider_type: Optional[str] = None) -> BaseEmailProvider:
    """Return appropriate email provider with safe fallback for unconfigured environments.

    Order of evaluation:
    1. If provider_type is explicitly specified (e.g. in test fixture), instantiate requested provider.
    2. If settings.EMAIL_PROVIDER == 'smtp', verify SMTP configuration:
       - If host configured, return SmtpEmailProvider.
       - If unconfigured, log warning and gracefully fall back to MockEmailProvider.
    3. If settings.EMAIL_PROVIDER == 'console', return ConsoleEmailProvider.
    4. Default: return MockEmailProvider.
    """
    selected = (provider_type or settings.EMAIL_PROVIDER).lower().strip()

    if selected == "smtp":
        smtp = SmtpEmailProvider()
        if smtp.is_configured():
            logger.info(f"Using SMTP email provider (host: {smtp.host}:{smtp.port})")
            return smtp
        logger.warning(
            "EMAIL_PROVIDER is set to 'smtp' but SMTP_HOST is not configured. "
            "Gracefully falling back to MockEmailProvider without throwing exceptions."
        )
        return get_default_mock_provider()

    if selected == "console":
        return ConsoleEmailProvider()

    return get_default_mock_provider()
