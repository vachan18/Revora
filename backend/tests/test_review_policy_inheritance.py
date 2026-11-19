"""Tests for Repository Review Policy Precedence, Inheritance, Validation, RBAC, and Auditability (Issue #116)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.organization import Organization
from app.models.repository import Repository
from app.models.review_configuration import ReviewConfiguration
from app.models.user import User


@pytest.fixture
def member_auth_headers() -> dict:
    token = create_access_token(
        subject="test-member-user-id",
        role="member",
        organization_id="test-org-id",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def viewer_auth_headers() -> dict:
    token = create_access_token(
        subject="test-viewer-user-id",
        role="viewer",
        organization_id="test-org-id",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_review_policy_system_defaults(client: AsyncClient, auth_headers: dict, db_session: AsyncSession):
    # Setup test org & repo
    org = Organization(id="test-org-id", name="Policy Test Org", slug="policy-test-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        id="policy-repo-1",
        organization_id=org.id,
        name="policy-repo-1",
        full_name="policy-org/policy-repo-1",
        owner_login="policy-org",
        default_branch="main",
        github_repo_id=9876543,
    )
    db_session.add(repo)
    await db_session.commit()

    # 1. Fetch effective policy with no custom configuration
    res = await client.get(f"/api/v1/repositories/{repo.id}/effective-policy", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["repository_id"] == repo.id
    assert data["version"] == 1
    assert data["effective_policy"]["provider"] == "gemini"
    assert data["effective_policy"]["severity_threshold"] == "medium"
    assert data["effective_policy"]["max_diff_size_kb"] == 500
    assert data["effective_policy"]["auto_suggest_fixes"] is True
    assert data["effective_policy"]["generate_unit_tests"] is True
    assert data["sources"]["provider"] == "system_default"
    assert data["sources"]["severity_threshold"] == "system_default"
    assert len(data["repository_overrides"]) == 0


@pytest.mark.asyncio
async def test_review_policy_organization_baseline_inheritance(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    org = Organization(id="org-baseline-id", name="Baseline Org", slug="baseline-org")
    db_session.add(org)
    await db_session.flush()

    # Create Organization Baseline policy with repository_id = None
    org_config = ReviewConfiguration(
        organization_id=org.id,
        repository_id=None,
        ai_providers="anthropic",
        min_severity_to_comment="high",
        max_diff_size_kb=800,
        rules_profile="balanced",
        auto_suggest_fixes=False,
    )
    db_session.add(org_config)

    repo = Repository(
        id="repo-inheriting",
        organization_id=org.id,
        name="repo-inheriting",
        full_name="baseline-org/repo-inheriting",
        owner_login="baseline-org",
        default_branch="main",
        github_repo_id=11223344,
    )
    db_session.add(repo)
    await db_session.commit()

    token = create_access_token(subject="user-baseline", role="admin", organization_id=org.id)
    headers = {"Authorization": f"Bearer {token}"}

    # Fetch effective policy: should inherit Org baseline
    res = await client.get(f"/api/v1/repositories/{repo.id}/effective-policy", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["effective_policy"]["provider"] == "anthropic"
    assert data["effective_policy"]["severity_threshold"] == "high"
    assert data["effective_policy"]["max_diff_size_kb"] == 800
    assert data["effective_policy"]["rules_profile"] == "balanced"
    assert data["effective_policy"]["auto_suggest_fixes"] is False
    assert data["sources"]["provider"] == "organization"
    assert data["sources"]["severity_threshold"] == "organization"
    assert data["sources"]["max_diff_size_kb"] == "organization"


@pytest.mark.asyncio
async def test_review_policy_repository_overrides_and_audit(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    org = Organization(id="org-override-id", name="Override Org", slug="override-org")
    db_session.add(org)
    await db_session.flush()

    user = User(
        id="test-admin-user-id",
        organization_id=org.id,
        email="admin@override.org",
        full_name="admin_user",
        hashed_password="pw",
        role="admin",
    )
    db_session.add(user)

    repo = Repository(
        id="repo-overrides",
        organization_id=org.id,
        name="repo-overrides",
        full_name="override-org/repo-overrides",
        owner_login="override-org",
        default_branch="main",
        github_repo_id=55667788,
    )
    db_session.add(repo)
    await db_session.commit()

    token = create_access_token(subject=user.id, role="admin", organization_id=org.id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Apply Repository Overrides
    update_payload = {
        "provider": "groq",
        "severity_threshold": "critical",
        "ignore_patterns": ["*.test.ts", "coverage/**"],
        "max_diff_size_kb": 1200,
        "auto_suggest_fixes": True,
        "generate_unit_tests": False,
    }
    put_res = await client.put(f"/api/v1/repositories/{repo.id}/policy", json=update_payload, headers=headers)
    assert put_res.status_code == 200
    updated_data = put_res.json()

    # Precedence: Repo overrides take effect
    assert updated_data["version"] == 2
    assert updated_data["effective_policy"]["provider"] == "groq"
    assert updated_data["effective_policy"]["severity_threshold"] == "critical"
    assert updated_data["effective_policy"]["ignore_patterns"] == ["*.test.ts", "coverage/**"]
    assert updated_data["effective_policy"]["max_diff_size_kb"] == 1200
    assert updated_data["effective_policy"]["generate_unit_tests"] is False
    assert updated_data["sources"]["provider"] == "repository"
    assert updated_data["sources"]["severity_threshold"] == "repository"
    assert updated_data["sources"]["max_diff_size_kb"] == "repository"

    # 2. Audit Trail reflects the update
    hist_res = await client.get(f"/api/v1/repositories/{repo.id}/policy/history", headers=headers)
    assert hist_res.status_code == 200
    history = hist_res.json()
    assert len(history) >= 1
    latest_audit = history[0]
    assert latest_audit["action"] == "review_policy.update"
    assert latest_audit["version"] == 2
    assert "provider" in latest_audit["changes"]
    assert latest_audit["changes"]["provider"]["new"] == "groq"
    assert latest_audit["actor_id"] == user.id

    # 3. Reset to organization baseline
    reset_res = await client.post(f"/api/v1/repositories/{repo.id}/policy/reset", headers=headers)
    assert reset_res.status_code == 200
    reset_data = reset_res.json()
    assert reset_data["version"] == 3
    # Overrides are wiped, source falls back to system_default/org
    assert reset_data["sources"]["provider"] == "system_default"
    assert len(reset_data["repository_overrides"]) == 0

    # 4. Verify Reset Audit Entry
    hist_res_2 = await client.get(f"/api/v1/repositories/{repo.id}/policy/history", headers=headers)
    assert hist_res_2.status_code == 200
    history_2 = hist_res_2.json()
    assert len(history_2) >= 2
    assert history_2[0]["action"] == "review_policy.reset"
    assert history_2[0]["version"] == 3


@pytest.mark.asyncio
async def test_review_policy_validation_rejections(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    org = Organization(id="test-org-id", name="Validation Org", slug="validation-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        id="repo-val",
        organization_id=org.id,
        name="repo-val",
        full_name="validation-org/repo-val",
        owner_login="validation-org",
        default_branch="main",
        github_repo_id=990011,
    )
    db_session.add(repo)
    await db_session.commit()

    # 1. Invalid provider name
    res1 = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"provider": "unsupported_llm_provider"},
        headers=auth_headers,
    )
    assert res1.status_code == 422

    # 2. Invalid severity threshold
    res2 = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"severity_threshold": "super_urgent_level"},
        headers=auth_headers,
    )
    assert res2.status_code == 422

    # 3. Max diff size out of bounds (too small < 10)
    res3 = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"max_diff_size_kb": 2},
        headers=auth_headers,
    )
    assert res3.status_code == 422

    # 4. Max diff size out of bounds (too large > 50,000)
    res4 = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"max_diff_size_kb": 999999},
        headers=auth_headers,
    )
    assert res4.status_code == 422

    # 5. Extra disallowed fields (extra="forbid")
    res5 = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"unauthorized_field": "injected_data"},
        headers=auth_headers,
    )
    assert res5.status_code == 422


@pytest.mark.asyncio
async def test_review_policy_rbac_permissions(
    client: AsyncClient,
    auth_headers: dict,
    member_auth_headers: dict,
    viewer_auth_headers: dict,
    db_session: AsyncSession,
):
    org = Organization(id="test-org-id", name="RBAC Org", slug="rbac-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        id="repo-rbac",
        organization_id=org.id,
        name="repo-rbac",
        full_name="rbac-org/repo-rbac",
        owner_login="rbac-org",
        default_branch="main",
        github_repo_id=77889900,
    )
    db_session.add(repo)
    await db_session.commit()

    # 1. Unauthenticated users cannot read or write policy
    unauth_get = await client.get(f"/api/v1/repositories/{repo.id}/effective-policy")
    assert unauth_get.status_code == 401
    unauth_put = await client.put(f"/api/v1/repositories/{repo.id}/policy", json={"severity_threshold": "high"})
    assert unauth_put.status_code == 401

    # 2. Viewer can READ effective policy and history
    viewer_get = await client.get(f"/api/v1/repositories/{repo.id}/effective-policy", headers=viewer_auth_headers)
    assert viewer_get.status_code == 200
    viewer_hist = await client.get(f"/api/v1/repositories/{repo.id}/policy/history", headers=viewer_auth_headers)
    assert viewer_hist.status_code == 200

    # 3. Viewer CANNOT edit policy (403 Forbidden)
    viewer_put = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"severity_threshold": "high"},
        headers=viewer_auth_headers,
    )
    assert viewer_put.status_code == 403

    # 4. Viewer CANNOT reset policy (403 Forbidden)
    viewer_reset = await client.post(
        f"/api/v1/repositories/{repo.id}/policy/reset",
        headers=viewer_auth_headers,
    )
    assert viewer_reset.status_code == 403

    # 5. Member CAN edit policy (200 OK)
    member_put = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"severity_threshold": "low"},
        headers=member_auth_headers,
    )
    assert member_put.status_code == 200

    # 6. Admin CAN edit policy (200 OK)
    admin_put = await client.put(
        f"/api/v1/repositories/{repo.id}/policy",
        json={"severity_threshold": "critical"},
        headers=auth_headers,
    )
    assert admin_put.status_code == 200
