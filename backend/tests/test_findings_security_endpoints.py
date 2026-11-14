"""Test suite for Finding Management and Static Security API Endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient
from app.core.security import create_access_token
from app.main import app
from app.models.organization import Organization
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.user import User


@pytest.mark.asyncio
async def test_findings_security_management_lifecycle(client: AsyncClient, auth_headers: dict):
    """Test finding dismissal, confirmation, and security metrics endpoints."""
    # 1. Test GET /findings/scanners/status
    res_status = await client.get("/api/v1/findings/scanners/status", headers=auth_headers)
    assert res_status.status_code == 200
    data_status = res_status.json()
    assert data_status["status"] == "active"
    tool_names = [s["tool"] for s in data_status["scanners"]]
    assert "bandit" in tool_names
    assert "ruff" in tool_names
    assert "eslint" in tool_names
    assert "semgrep" in tool_names
    assert "secret_scanner" in tool_names
    assert "dependency_scanner" in tool_names

    # 2. Setup Repository and PR via API
    repo_res = await client.post(
        "/api/v1/repositories",
        json={
            "github_repo_id": 998877,
            "organization_id": "test-sec-org",
            "name": "crypto-vault",
            "full_name": "sec-team/crypto-vault",
            "owner_login": "sec-team",
        },
        headers=auth_headers,
    )
    assert repo_res.status_code == 201
    repo_id = repo_res.json()["id"]

    pr_res = await client.post(
        "/api/v1/pull-requests",
        json={
            "repository_id": repo_id,
            "pr_number": 12,
            "title": "feat: add secure vault keys",
            "author_login": "sec-team",
            "source_branch": "feat/vault",
            "target_branch": "main",
            "head_sha": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
            "base_sha": "f6e5d4c3b2a1f6e5d4c3b2a1f6e5d4c3b2a1f6e5",
        },
        headers=auth_headers,
    )
    assert pr_res.status_code == 201
    pr_id = pr_res.json()["id"]

    # 3. Create Review
    review_res = await client.post(
        "/api/v1/reviews",
        json={
            "pull_request_id": pr_id,
            "repository_id": repo_id,
            "commit_sha": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
        },
        headers=auth_headers,
    )
    assert review_res.status_code == 201
    review_id = review_res.json()["id"]

    # 4. Create Finding with Security Attributes
    finding_payload = {
        "review_id": review_id,
        "repository_id": repo_id,
        "file_path": "src/vault/crypto.py",
        "line_start": 42,
        "line_end": 42,
        "severity": "critical",
        "category": "security",
        "title": "Command Injection via shell=True",
        "message": "Dangerous subprocess execution with shell=True",
        "source": "bandit",
        "rule_id": "B602",
        "cwe_id": "CWE-78",
        "owasp_category": "A03:2021 — Injection",
        "finding_status": "open",
    }
    finding_res = await client.post("/api/v1/findings", json=finding_payload, headers=auth_headers)
    assert finding_res.status_code == 201
    finding_data = finding_res.json()
    finding_id = finding_data["id"]
    assert finding_data["source"] == "bandit"
    assert finding_data["cwe_id"] == "CWE-78"

    # 5. Test GET /findings/security/metrics
    res_metrics = await client.get(f"/api/v1/findings/security/metrics?repository_id={repo_id}", headers=auth_headers)
    assert res_metrics.status_code == 200
    metrics = res_metrics.json()
    assert metrics["total_findings"] >= 1
    assert metrics["findings_by_severity"]["critical"] >= 1
    assert metrics["findings_by_source"]["bandit"] >= 1
    assert "CWE-78" in metrics["findings_by_cwe"]

    # 6. Test POST /findings/{id}/confirm
    res_confirm = await client.post(f"/api/v1/findings/{finding_id}/confirm", headers=auth_headers)
    assert res_confirm.status_code == 200
    assert res_confirm.json()["finding_status"] == "confirmed"

    # 7. Test POST /findings/{id}/dismiss (False Positive Dismissal)
    dismiss_payload = {
        "dismissal_reason": "Verified in sandbox: command is strictly validated against static allowlist."
    }
    res_dismiss = await client.post(
        f"/api/v1/findings/{finding_id}/dismiss",
        json=dismiss_payload,
        headers=auth_headers,
    )
    assert res_dismiss.status_code == 200
    dismissed = res_dismiss.json()
    assert dismissed["finding_status"] == "dismissed_false_positive"
    assert dismissed["dismissal_reason"] == dismiss_payload["dismissal_reason"]
    assert dismissed["is_resolved"] is True

    # 8. Test POST /reviews/scan-static
    scan_payload = {
        "diff_text": """--- a/src/app.py
+++ b/src/app.py
@@ -1,3 +1,3 @@
 def test():
-    pass
+    AKIA1234567890ABCDEF = 'secret'
""",
        "commit_sha": "abc1234",
    }
    res_scan = await client.post("/api/v1/reviews/scan-static", json=scan_payload, headers=auth_headers)
    assert res_scan.status_code == 200
    scan_data = res_scan.json()
    assert len(scan_data["findings"]) >= 1
    assert any(f["cwe_id"] == "CWE-798" for f in scan_data["findings"])