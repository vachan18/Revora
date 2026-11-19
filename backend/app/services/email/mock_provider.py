"""Mock and Console Email Providers for Local Development and Testing (Issue #96)."""

import logging
import uuid
from typing import List, Optional

from app.services.email.interface import BaseEmailProvider, EmailDeliveryResult, EmailMessage

logger = logging.getLogger("revora.email.mock")


class MockEmailProvider(BaseEmailProvider):
    """In-memory email delivery provider for automated tests and isolated sandbox runs."""

    def __init__(self, simulate_failure: bool = False, failure_error: str = "Simulated delivery failure"):
        self.sent_emails: List[EmailMessage] = []
        self.simulate_failure = simulate_failure
        self.failure_error = failure_error

    @property
    def provider_name(self) -> str:
        return "mock"

    async def send_email(self, message: EmailMessage) -> EmailDeliveryResult:
        if self.simulate_failure:
            logger.warning(
                f"[MockEmailProvider] Simulated email delivery failure to {message.recipients}: {self.failure_error}"
            )
            return EmailDeliveryResult(
                success=False,
                message_id="",
                provider=self.provider_name,
                recipient_count=len(message.recipients),
                error_message=self.failure_error,
            )

        self.sent_emails.append(message)
        msg_id = f"mock-{uuid.uuid4()}"
        logger.info(
            f"[MockEmailProvider] Stored message {msg_id} to {message.recipients} (Subject: '{message.subject}', "
            f"Category: {message.category})"
        )

        return EmailDeliveryResult(
            success=True,
            message_id=msg_id,
            provider=self.provider_name,
            recipient_count=len(message.recipients),
        )

    async def check_health(self) -> bool:
        return not self.simulate_failure

    def clear(self) -> None:
        """Clear all in-memory recorded emails."""
        self.sent_emails.clear()

    def get_last_email(self) -> Optional[EmailMessage]:
        """Return the most recently dispatched email message."""
        return self.sent_emails[-1] if self.sent_emails else None

    def find_emails_by_recipient(self, recipient: str) -> List[EmailMessage]:
        """Filter dispatched emails by recipient email address."""
        return [m for m in self.sent_emails if recipient in m.recipients]


class ConsoleEmailProvider(MockEmailProvider):
    """Logs outgoing emails cleanly to stdout/logger for developer observation."""

    @property
    def provider_name(self) -> str:
        return "console"

    async def send_email(self, message: EmailMessage) -> EmailDeliveryResult:
        result = await super().send_email(message)
        if result.success:
            print(
                f"\n======== [DEV CONSOLE EMAIL] ========\n"
                f"To: {', '.join(message.recipients)}\n"
                f"Subject: {message.subject}\n"
                f"Category: {message.category} | Severity: {message.severity}\n"
                f"-------------------------------------\n"
                f"{message.text_content or message.html_content[:300] + '...'}\n"
                f"=====================================\n"
            )
        return result
