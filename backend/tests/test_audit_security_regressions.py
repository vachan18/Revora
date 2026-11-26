"""Regression tests for the end-to-end security audit fixes.

Each test pins one confirmed defect so it cannot come back:
tenant takeover at signup, user-management privilege escalation, fail-open tenant checks for users without an
organization, unscoped GitHub integration endpoints, unauthenticated MCP access, refresh tokens used as access
tokens, and webhook deliveries stuck in "processing" after a failed transaction.
"""

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.user import User
from app.models.webhook_delivery import WebhookDelivery
from app.review_engine.repo_intelligence.analyzer import RepoIntelligenceAnalyzer
from app.services.webhook_service import WebhookService

# Generated per run so no credential-shaped literal is committed (secret scanners flag those).
_TEST_PASSWORD = secrets.token_urlsafe(24)


def _headers(user_id: str, role: str, org_id: str | None) -> dict:
    return {"Authorization": f"Bearer {create_access_token(subject=user_id, role=role, organization_id=org_id)}"}


async def _seed_tenant(db: AsyncSession, suffix: str, *, with_installation: bool = False) -> Repository:
    org = Organization(id=f"org-{suffix}", name=f"Org {suffix}", slug=f"org-{suffix}")
    db.add(org)
    install_pk = None
    if with_installation:
        inst = GitHubInstallation(
            id=f"inst-{suffix}",
            installation_id=abs(hash(suffix)) % 10_000_000 + 1,
            organization_id=org.id,
            account_login=f"org-{suffix}",
            account_type="Organization",
            repository_selection="all",
            is_active=True,
        )
        db.add(inst)
        install_pk = inst.id
    repo = Repository(
        id=f"repo-{suffix}",
        organization_id=org.id,
        installation_id=install_pk,
        github_repo_id=abs(hash("repo" + suffix)) % 10_000_000 + 1,
        name=f"repo-{suffix}",
        full_name=f"org-{suffix}/repo-{suffix}",
        owner_login=f"org-{suffix}",
    )
    db.add(repo)
    await db.commit()
    return repo


async def _seed_security_finding(db: AsyncSession, repo: Repository, finding_id: str, title: str) -> ReviewFinding:
    pr = PullRequest(
        id=f"pr-{finding_id}",
        repository_id=repo.id,
        pr_number=1,
        title="PR",
        author_login="dev",
        source_branch="feature",
        target_branch="main",
        head_sha="sha",
        base_sha="base",
    )
    review = Review(
        id=f"rev-{finding_id}", repository_id=repo.id, pull_request_id=pr.id, commit_sha="sha", status="completed"
    )
    finding = ReviewFinding(
        id=finding_id,
        review_id=review.id,
        repository_id=repo.id,
        file_path="secret.py",
        line_start=1,
        line_end=1,
        severity="critical",
        category="security",
        title=title,
        message="Credential committed to source.",
    )
    db.add_all([pr, review, finding])
    await db.commit()
    return finding


# ── Signup cannot join (or take over) an existing organization ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_register_with_existing_org_name_is_rejected_not_joined(client: AsyncClient, db_session: AsyncSession):
    first = await client.post(
        "/api/v1/auth/register",
        json={"email": "founder@acme.dev", "password": _TEST_PASSWORD, "organization_name": "Acme Corp"},
    )
    assert first.status_code in (200, 201), first.text
    assert first.json()["role"] == "admin"

    attacker = await client.post(
        "/api/v1/auth/register",
        json={"email": "intruder@evil.dev", "password": _TEST_PASSWORD, "organization_name": "acme corp"},
    )
    assert attacker.status_code == 409

    intruder = (await db_session.execute(select(User).where(User.email == "intruder@evil.dev"))).scalar_one_or_none()
    assert intruder is None


@pytest.mark.asyncio
async def test_register_blank_org_name_creates_user_without_org(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "solo@acme.dev", "password": _TEST_PASSWORD, "organization_name": "   "},
    )
    assert resp.status_code in (200, 201), resp.text
    body = resp.json()
    assert body["organization_id"] is None
    assert body["role"] == "member"


# ── User management authorization ───────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_member_cannot_promote_self_to_admin(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "um1")
    member = User(id="member-um1", email="m@um1.dev", hashed_password="x", role="member", organization_id="org-um1")
    db_session.add(member)
    await db_session.commit()

    resp = await client.patch(
        "/api/v1/users/member-um1", json={"role": "admin"}, headers=_headers("member-um1", "member", "org-um1")
    )
    assert resp.status_code == 403
    await db_session.refresh(member)
    assert member.role == "member"


@pytest.mark.asyncio
async def test_user_can_update_own_name(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "um2")
    db_session.add(User(id="member-um2", email="m@um2.dev", hashed_password="x", role="member", organization_id="org-um2"))
    await db_session.commit()

    resp = await client.patch(
        "/api/v1/users/member-um2", json={"full_name": "New Name"}, headers=_headers("member-um2", "member", "org-um2")
    )
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "New Name"


@pytest.mark.asyncio
async def test_admin_cannot_read_or_modify_users_in_other_tenant(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "ua")
    await _seed_tenant(db_session, "ub")
    db_session.add(User(id="victim-ub", email="v@ub.dev", hashed_password="x", role="admin", organization_id="org-ub"))
    await db_session.commit()
    attacker = _headers("admin-ua", "admin", "org-ua")

    assert (await client.get("/api/v1/users/victim-ub", headers=attacker)).status_code == 404
    assert (await client.patch("/api/v1/users/victim-ub", json={"is_active": False}, headers=attacker)).status_code == 404


@pytest.mark.asyncio
async def test_admin_can_change_role_in_own_org_but_not_own_role(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "uc")
    db_session.add_all(
        [
            User(id="admin-uc", email="a@uc.dev", hashed_password="x", role="admin", organization_id="org-uc"),
            User(id="member-uc", email="m@uc.dev", hashed_password="x", role="member", organization_id="org-uc"),
        ]
    )
    await db_session.commit()
    admin = _headers("admin-uc", "admin", "org-uc")

    ok = await client.patch("/api/v1/users/member-uc", json={"role": "viewer"}, headers=admin)
    assert ok.status_code == 200 and ok.json()["role"] == "viewer"
    assert (await client.patch("/api/v1/users/admin-uc", json={"role": "member"}, headers=admin)).status_code == 403
    assert (await client.patch("/api/v1/users/member-uc", json={"role": "owner"}, headers=admin)).status_code == 422


@pytest.mark.asyncio
async def test_list_users_ignores_organization_query_param(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "ul")
    db_session.add(User(id="u-ul", email="u@ul.dev", hashed_password="x", role="member", organization_id="org-ul"))
    await db_session.commit()

    resp = await client.get("/api/v1/users?organization_id=org-ul", headers=_headers("orgless", "member", None))
    assert resp.status_code == 200
    assert resp.json()["items"] == []


@pytest.mark.asyncio
async def test_me_for_deleted_user_is_not_fabricated(client: AsyncClient):
    resp = await client.get("/api/v1/users/me", headers=_headers("ghost-user", "member", "org-x"))
    assert resp.status_code == 404


# ── Users without an organization are not a wildcard tenant ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_orgless_user_cannot_read_any_tenant_repository(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "ol")
    orgless = _headers("orgless-user", "member", None)

    assert (await client.get("/api/v1/repositories/repo-ol", headers=orgless)).status_code == 403
    listing = await client.get("/api/v1/repositories", headers=orgless)
    assert listing.status_code == 200
    assert listing.json()["items"] == []
    assert listing.json()["total"] == 0


@pytest.mark.asyncio
async def test_orgless_user_cannot_read_fix_proposals_of_any_tenant(client: AsyncClient, db_session: AsyncSession):
    repo = await _seed_tenant(db_session, "fp")
    await _seed_security_finding(db_session, repo, "finding-fp", "t")
    db_session.add(User(id="orgless-fp", email="o@fp.dev", hashed_password="x", role="member"))
    await db_session.commit()

    resp = await client.get("/api/v1/findings/finding-fp/fix-proposals", headers=_headers("orgless-fp", "member", None))
    assert resp.status_code == 403


# ── GitHub integration endpoints are tenant-scoped ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_integration_diff_and_files_blocked_across_tenants(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "gha", with_installation=True)
    other = _headers("user-ghb", "member", "org-ghb")

    for path in (
        "/api/v1/integrations/github/repositories/repo-gha/pull-requests",
        "/api/v1/integrations/github/repositories/repo-gha/pull-requests/1/diff",
        "/api/v1/integrations/github/repositories/repo-gha/pull-requests/1/files",
    ):
        assert (await client.get(path, headers=other)).status_code == 403, path


@pytest.mark.asyncio
async def test_sync_rejects_other_tenants_installation(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "sya", with_installation=True)
    inst = (await db_session.execute(select(GitHubInstallation).where(GitHubInstallation.id == "inst-sya"))).scalar_one()

    resp = await client.post(
        "/api/v1/integrations/github/sync",
        json={"installation_id": inst.installation_id},
        headers=_headers("admin-syb", "admin", "org-syb"),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_orgless_user_sees_no_installations(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "ins", with_installation=True)
    resp = await client.get("/api/v1/integrations/github/installations", headers=_headers("orgless", "member", None))
    assert resp.status_code == 200
    assert resp.json() == []


# ── Token type separation ─────────────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_refresh_token_is_not_accepted_as_access_token(client: AsyncClient, db_session: AsyncSession):
    await _seed_tenant(db_session, "rt")
    refresh = create_refresh_token(subject="user-rt", role="admin", organization_id="org-rt")
    resp = await client.get("/api/v1/repositories", headers={"Authorization": f"Bearer {refresh}"})
    assert resp.status_code == 401


# ── MCP requires real credentials and stays inside the caller's tenant ────────────────────────────────────


_MCP_LIST = {"jsonrpc": "2.0", "id": "1", "method": "tools/list"}


@pytest.mark.asyncio
async def test_mcp_rejects_arbitrary_api_key(client: AsyncClient):
    resp = await client.post("/api/v1/mcp", json=_MCP_LIST, headers={"X-API-Key": "anything-goes"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_mcp_accepts_revora_access_token(client: AsyncClient):
    resp = await client.post("/api/v1/mcp", json=_MCP_LIST, headers=_headers("user-mcp", "viewer", "org-mcp"))
    assert resp.status_code == 200
    assert resp.json()["result"]["tools"]


@pytest.mark.asyncio
async def test_mcp_security_findings_are_tenant_scoped(client: AsyncClient, db_session: AsyncSession):
    repo = await _seed_tenant(db_session, "mcpa")
    await _seed_security_finding(db_session, repo, "finding-mcpa", "Hardcoded credential")
    call = {
        "jsonrpc": "2.0",
        "id": "2",
        "method": "tools/call",
        "params": {"name": "get_security_findings", "arguments": {"repository_id": repo.id}},
    }

    other = await client.post("/api/v1/mcp", json=call, headers=_headers("user-mcpb", "member", "org-mcpb"))
    assert other.status_code == 200
    assert "Hardcoded credential" not in other.text

    own = await client.post("/api/v1/mcp", json=call, headers=_headers("user-mcpa", "member", "org-mcpa"))
    assert "Hardcoded credential" in own.text


def test_repo_context_without_disk_never_reads_server_files(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\ndependencies=['fastapi']\n", encoding="utf-8")
    (tmp_path / "secrets.py").write_text("def leaked_symbol():\n    return 1\n", encoding="utf-8")
    (tmp_path / "pkg").mkdir()

    intel = RepoIntelligenceAnalyzer.analyze_repository(
        root_path=str(tmp_path), changed_files=["secrets.py"], read_disk=False
    )
    assert intel.top_directories == []
    assert intel.related_symbols == []
    assert intel.key_dependencies == []


# ── Webhook deliveries are never stuck after a failed transaction ─────────────────────────────────────────


@pytest.mark.asyncio
async def test_webhook_failure_marks_delivery_failed_and_allows_redelivery(db_session: AsyncSession, monkeypatch):
    secret = settings.GITHUB_WEBHOOK_SECRET or "dev-webhook-secret-12345"
    monkeypatch.setattr(settings, "GITHUB_WEBHOOK_SECRET", secret)
    db_session.add(Organization(id="org-wh", name="Org WH", slug="dup-slug"))
    await db_session.commit()

    service = WebhookService(db_session)

    async def failing_route(event_type, action, payload):
        # Leaves the transaction needing a rollback, like a real constraint violation mid-handler.
        db_session.add(Organization(name="Dup", slug="dup-slug"))
        await db_session.flush()

    monkeypatch.setattr(service, "_route_event", failing_route)
    body = json.dumps({"zen": "z", "timestamp": datetime.now(timezone.utc).isoformat()}).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    with pytest.raises(Exception):  # noqa: B017 - the original handler error is re-raised to the API layer
        await service.process_webhook("ping", body, sig, "delivery-stuck-1")

    status = (
        await db_session.execute(select(WebhookDelivery.status).where(WebhookDelivery.delivery_id == "delivery-stuck-1"))
    ).scalar_one()
    assert status == "failed"
    assert await service.is_duplicate_delivery("delivery-stuck-1") is False


def test_repo_context_does_not_read_sibling_directory_with_shared_prefix(tmp_path):
    root = tmp_path / "repo"
    sibling = tmp_path / "repo-x"
    root.mkdir()
    sibling.mkdir()
    (sibling / "leak.py").write_text("def sibling_symbol():\n    return 1\n", encoding="utf-8")

    intel = RepoIntelligenceAnalyzer.analyze_repository(root_path=str(root), changed_files=["../repo-x/leak.py"])
    assert all(s.symbol_name != "sibling_symbol" for s in intel.related_symbols)
