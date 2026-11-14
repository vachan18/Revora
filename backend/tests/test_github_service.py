"""Test GitHub Integration Service."""

import hashlib
import hmac

from app.core.config import settings
from app.integrations.github import GitHubService


def test_github_webhook_hmac_verification():
    secret = "test-webhook-secret-12345"
    settings.GITHUB_WEBHOOK_SECRET = secret
    payload = b'{"action":"opened","pull_request":{"number":1}}'

    # Compute valid signature
    mac = hmac.new(secret.encode("utf-8"), msg=payload, digestmod=hashlib.sha256)
    valid_sig = f"sha256={mac.hexdigest()}"

    assert GitHubService.verify_webhook_signature(payload, valid_sig) is True
    assert GitHubService.verify_webhook_signature(payload, "sha256=invalidsignature") is False
    assert GitHubService.verify_webhook_signature(payload, None) is False

