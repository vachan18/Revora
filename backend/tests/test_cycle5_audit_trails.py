"""Tests for Cycle 5 Audit Trails & Secret Sanitization (Section 2)."""

import json
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.user import User
from app.services.audit_service import AuditService, sanitize_audit_details


def test_audit_details_secret_sanitization():
    """Verify recursive redaction of credentials, API keys, and sensitive tokens."""
    payload = {
        "user_email": "engineer@revora.ai",
        "action": "oauth_token_exchange",
        "credentials": {
            "password": "super-secret-password-123",
            "api_key": "sk-real-live-api-key-test",
            "refresh_token": "rt-12345-token",
        },
        "nested_list": [
            {"secret": "webhook-secret-value", "public_info": "safe_metric_data"},
            {"access_token": "bearer-jwt-token"},
        ],
        "safe_data": {
            "repository": "revora-core",
            "findings_count": 5,
        },
    }

    sanitized_json = sanitize_audit_details(payload)
    assert sanitized_json is not None
    data = json.loads(sanitized_json)

    assert data["credentials"]["password"] == "[REDACTED]"
    assert data["credentials"]["api_key"] == "[REDACTED]"
    assert data["credentials"]["refresh_token"] == "[REDACTED]"
    assert data["nested_list"][0]["secret"] == "[REDACTED]"
    assert data["nested_list"][0]["public_info"] == "safe_metric_data"
    assert data["nested_list"][1]["access_token"] == "[REDACTED]"
    assert data["safe_data"]["repository"] == "revora-core"
    assert data["safe_data"]["findings_count"] == 5


@pytest.mark.asyncio
async def test_audit_service_event_recording_and_querying(db_session: AsyncSession):
    service = AuditService(db_session)

    org = Organization(name="Audit Org", slug="audit-org")
    db_session.add(org)
    await db_session.commit()
    await db_session.refresh(org)

    # Record multiple events
    await service.record_event(
        action="AUTH_LOGIN",
        resource_type="user",
        resource_id="user-123",
        organization_id=org.id,
        user_id="user-123",
        details={"ip": "192.168.1.1", "password": "should-be-scrubbed"},
    )

    await service.record_event(
        action="REPO_INSTALLED",
        resource_type="repository",
        resource_id="repo-456",
        organization_id=org.id,
        user_id="user-123",
        details={"repo_name": "revora-core", "api_key": "should-be-scrubbed"},
    )

    # Query all events for organization
    logs, total = await service.list_logs(organization_id=org.id)
    assert total == 2
    assert len(logs) == 2

    # Verify sanitization in persisted records
    login_log = next(log for log in logs if log.action == "AUTH_LOGIN")
    details = json.loads(login_log.details)
    assert details["password"] == "[REDACTED]"
    assert details["ip"] == "192.168.1.1"

    # Query filtered by action
    repo_logs, repo_total = await service.list_logs(organization_id=org.id, action="REPO_INSTALLED")
    assert repo_total == 1
    assert repo_logs[0].resource_id == "repo-456"
