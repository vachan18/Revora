"""GitHub App & Integration Service."""

import hmac
import hashlib
from typing import Optional
from app.core.config import settings
from app.core.logging import logger


class GitHubService:
    def __init__(self):
        self.app_id = settings.GITHUB_APP_ID
        self.webhook_secret = settings.GITHUB_WEBHOOK_SECRET

    @staticmethod
    def verify_webhook_signature(payload_bytes: bytes, signature_header: Optional[str]) -> bool:
        """Verify GitHub HMAC-SHA256 signature."""
        if not settings.GITHUB_WEBHOOK_SECRET or not signature_header:
            return False

        if not signature_header.startswith("sha256="):
            return False

        expected_sig = signature_header.split("sha256=")[1]
        mac = hmac.new(
            settings.GITHUB_WEBHOOK_SECRET.encode("utf-8"),
            msg=payload_bytes,
            digestmod=hashlib.sha256,
        )
        return hmac.compare_digest(mac.hexdigest(), expected_sig)

