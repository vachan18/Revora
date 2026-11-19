"""Email Provider Interface and Data Structures (Issue #96)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class EmailMessage:
    to: Union[str, List[str]]
    subject: str
    html_content: str
    text_content: Optional[str] = None
    category: str = "general"
    severity: str = "info"
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def recipients(self) -> List[str]:
        if isinstance(self.to, str):
            return [self.to]
        return list(self.to)


@dataclass
class EmailDeliveryResult:
    success: bool
    message_id: str
    provider: str
    recipient_count: int
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=utc_now)


class BaseEmailProvider(ABC):
    """Abstract interface defining contract for all email delivery providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the email delivery provider."""
        ...

    @abstractmethod
    async def send_email(self, message: EmailMessage) -> EmailDeliveryResult:
        """Send an email message asynchronously."""
        ...

    @abstractmethod
    async def check_health(self) -> bool:
        """Verify provider availability and connection health."""
        ...
