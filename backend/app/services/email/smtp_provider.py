"""Standard SMTP Email Delivery Provider (Issue #96)."""

import asyncio
import logging
import smtplib
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from app.core.config import settings
from app.services.email.interface import BaseEmailProvider, EmailDeliveryResult, EmailMessage

logger = logging.getLogger("revora.email.smtp")


class SmtpEmailProvider(BaseEmailProvider):
    """Asynchronous SMTP delivery provider using standard library smtplib in non-blocking threads."""

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        from_email: Optional[str] = None,
        from_name: Optional[str] = None,
        use_tls: Optional[bool] = None,
        use_ssl: Optional[bool] = None,
        timeout: Optional[float] = None,
    ):
        self.host = host or settings.SMTP_HOST
        self.port = port or settings.SMTP_PORT
        self.username = username or settings.SMTP_USER
        self.password = password or settings.SMTP_PASSWORD
        self.from_email = from_email or settings.SMTP_FROM_EMAIL
        self.from_name = from_name or settings.SMTP_FROM_NAME
        self.use_tls = use_tls if use_tls is not None else settings.SMTP_USE_TLS
        self.use_ssl = use_ssl if use_ssl is not None else settings.SMTP_USE_SSL
        self.timeout = timeout or settings.SMTP_TIMEOUT_SECONDS

    @property
    def provider_name(self) -> str:
        return "smtp"

    def is_configured(self) -> bool:
        """Check whether minimum required SMTP parameters are configured."""
        return bool(self.host and len(self.host.strip()) > 0)

    async def send_email(self, message: EmailMessage) -> EmailDeliveryResult:
        """Deliver email message via SMTP in an asyncio thread pool worker."""
        if not self.is_configured():
            err = "SMTP provider is not configured (missing SMTP_HOST)."
            logger.warning(f"[SmtpEmailProvider] Cannot deliver email: {err}")
            return EmailDeliveryResult(
                success=False,
                message_id="",
                provider=self.provider_name,
                recipient_count=len(message.recipients),
                error_message=err,
            )

        msg_id = f"smtp-{uuid.uuid4()}"

        try:
            # Build MIME envelope
            mime_msg = MIMEMultipart("alternative")
            mime_msg["Subject"] = message.subject
            from_header = f"{self.from_name} <{self.from_email}>" if self.from_name else self.from_email
            mime_msg["From"] = from_header
            mime_msg["To"] = ", ".join(message.recipients)
            mime_msg["Message-ID"] = f"<{msg_id}@revora.dev>"

            # Text part (fallback)
            if message.text_content:
                text_part = MIMEText(message.text_content, "plain", "utf-8")
                mime_msg.attach(text_part)

            # HTML part
            html_part = MIMEText(message.html_content, "html", "utf-8")
            mime_msg.attach(html_part)

            # Perform blocking SMTP send inside worker thread to avoid blocking event loop
            await asyncio.to_thread(self._sync_send_smtp, mime_msg, message.recipients)

            logger.info(
                f"[SmtpEmailProvider] Successfully delivered email {msg_id} to {message.recipients} via {self.host}:{self.port}"
            )
            return EmailDeliveryResult(
                success=True,
                message_id=msg_id,
                provider=self.provider_name,
                recipient_count=len(message.recipients),
            )

        except Exception as exc:
            err_msg = f"SMTP dispatch failed: {str(exc)}"
            logger.error(f"[SmtpEmailProvider] Error dispatching to {message.recipients}: {err_msg}", exc_info=True)
            return EmailDeliveryResult(
                success=False,
                message_id=msg_id,
                provider=self.provider_name,
                recipient_count=len(message.recipients),
                error_message=err_msg,
            )

    def _sync_send_smtp(self, mime_msg: MIMEMultipart, recipients: list[str]) -> None:
        """Synchronous SMTP worker invoked within asyncio.to_thread."""
        server_cls = smtplib.SMTP_SSL if self.use_ssl else smtplib.SMTP

        with server_cls(self.host, self.port, timeout=self.timeout) as server:
            if not self.use_ssl and self.use_tls:
                server.starttls()

            if self.username and self.password:
                server.login(self.username, self.password)

            server.send_message(mime_msg, from_addr=self.from_email, to_addrs=recipients)

    async def check_health(self) -> bool:
        """Probe SMTP server connection health with a no-op NOOP command."""
        if not self.is_configured():
            return False

        def _sync_ping() -> bool:
            try:
                server_cls = smtplib.SMTP_SSL if self.use_ssl else smtplib.SMTP
                with server_cls(self.host, self.port, timeout=self.timeout) as server:
                    status, _ = server.noop()
                    return status == 250
            except Exception:
                return False

        try:
            return await asyncio.to_thread(_sync_ping)
        except Exception:
            return False
