"""Email Delivery and Templating Package (Issue #96)."""

from app.services.email.factory import get_default_mock_provider, get_email_provider
from app.services.email.interface import BaseEmailProvider, EmailDeliveryResult, EmailMessage
from app.services.email.mock_provider import ConsoleEmailProvider, MockEmailProvider
from app.services.email.smtp_provider import SmtpEmailProvider
from app.services.email.templates import render_critical_security_alert, render_review_digest

__all__ = [
    "BaseEmailProvider",
    "EmailMessage",
    "EmailDeliveryResult",
    "MockEmailProvider",
    "ConsoleEmailProvider",
    "SmtpEmailProvider",
    "get_email_provider",
    "get_default_mock_provider",
    "render_critical_security_alert",
    "render_review_digest",
]
