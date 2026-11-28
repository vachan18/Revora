"""Role-based post-sign-in onboarding (Issue #145)."""

import json
from typing import Optional

import pytest
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.core.config import settings
from app.core.security import create_access_token, get_password_hash
from app.models.ai_provider import AIProvider
from app.models.audit_log import AuditLog
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.repository import Repository
from app.models.review_configuration import ReviewConfiguration
from app.models.user import User
from app.services.auth_service import AuthService

BASE = "/api/v1/users/me"


async def _make_org(db: AsyncSession, name: str = "Acme") -> Organization:
    org = Organization(name=name, slug=name.lower())
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return org


async def _make_user(
    db: AsyncSession, email: str, role: str = "member", org_id: Optional[str] = None, **extra
) -> tuple[User, dict]:
    user = User(email=email, hashed_password=get_password_hash("pw-123456"), role=role, organization_id=org_id, **extra)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    token = create_access_token(subject=user.id, role=role, organization_id=org_id, email=email)
    return user, {"Authorization": f"Bearer {token}"}


async def _register_admin(client: AsyncClient, email: str = "owner@acme.io", org: str = "Acme Corp") -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "S3cure-pass!", "full_name": "Owner", "organization_name": org},
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# --- Status and redirect inputs ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_new_registered_admin_starts_onboarding(client: AsyncClient):
    headers = await _register_admin(client)

    me = (await client.get(BASE, headers=headers)).json()
    assert me["onboarding_completed"] is False
    assert me["onboarding_step"] == 0
    assert me["github_login"] is None

    status = (await client.get(f"{BASE}/onboarding", headers=headers)).json()
    assert status["flow"] == "admin"
    assert status["completed"] is False
    assert status["total_steps"] == 4
    assert status["needs_workspace"] is False
    items = {i["id"]: i["done"] for i in status["checklist"]}
    assert items == {"workspace": True, "ai_provider": False, "github_app": False, "repositories": False}
    assert status["checklist_complete"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["member", "viewer"])
async def test_members_and_viewers_get_the_welcome_flow(client: AsyncClient, db_session: AsyncSession, role: str):
    org = await _make_org(db_session)
    _, headers = await _make_user(db_session, f"{role}@acme.io", role=role, org_id=org.id)

    status = (await client.get(f"{BASE}/onboarding", headers=headers)).json()
    assert status["flow"] == "member"
    assert status["total_steps"] == 3
    assert status["needs_workspace"] is False
    assert [i["id"] for i in status["checklist"]] == ["github_link", "tour"]


@pytest.mark.asyncio
async def test_github_oauth_admin_without_org_needs_workspace(client: AsyncClient, db_session: AsyncSession):
    _, headers = await _make_user(db_session, "gh@acme.io", role="admin", org_id=None)

    status = (await client.get(f"{BASE}/onboarding", headers=headers)).json()
    assert status["flow"] == "admin"
    assert status["needs_workspace"] is True
    assert status["checklist"][0] == {
        "id": "workspace",
        "label": "Create your workspace",
        "done": False,
        "href": "/onboarding",
    }


@pytest.mark.asyncio
async def test_admin_checklist_reflects_real_setup_and_is_tenant_scoped(client: AsyncClient, db_session: AsyncSession):
    org = await _make_org(db_session, "Acme")
    other = await _make_org(db_session, "Globex")
    _, headers = await _make_user(db_session, "admin@acme.io", role="admin", org_id=org.id)

    # Another tenant's setup must never count toward this organization's checklist.
    db_session.add(AIProvider(organization_id=other.id, provider_name="groq", model_name="llama"))
    other_install = GitHubInstallation(installation_id=999, organization_id=other.id, account_login="globex")
    db_session.add(other_install)
    db_session.add(
        Repository(github_repo_id=999, organization_id=other.id, name="g", full_name="globex/g", owner_login="globex")
    )
    await db_session.commit()

    status = (await client.get(f"{BASE}/onboarding", headers=headers)).json()
    assert {i["id"]: i["done"] for i in status["checklist"]} == {
        "workspace": True,
        "ai_provider": False,
        "github_app": False,
        "repositories": False,
    }

    db_session.add(AIProvider(organization_id=org.id, provider_name="gemini", model_name="gemini-2.5-pro"))
    db_session.add(GitHubInstallation(installation_id=1, organization_id=org.id, account_login="acme"))
    db_session.add(
        Repository(github_repo_id=1, organization_id=org.id, name="api", full_name="acme/api", owner_login="acme")
    )
    await db_session.commit()

    status = (await client.get(f"{BASE}/onboarding", headers=headers)).json()
    assert all(i["done"] for i in status["checklist"])
    assert status["checklist_complete"] is True


# --- Progress -----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_save_step_persists_and_allows_going_back(client: AsyncClient):
    headers = await _register_admin(client)

    for step in (2, 1):
        resp = await client.post(f"{BASE}/onboarding/step", json={"step": step}, headers=headers)
        assert resp.status_code == 200
        assert resp.json()["current_step"] == step
    assert (await client.get(BASE, headers=headers)).json()["onboarding_step"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("step", [-1, 5])
async def test_save_step_rejects_out_of_range(client: AsyncClient, step: int):
    headers = await _register_admin(client)
    resp = await client.post(f"{BASE}/onboarding/step", json={"step": step}, headers=headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_save_step_rejects_unknown_fields(client: AsyncClient):
    headers = await _register_admin(client)
    resp = await client.post(
        f"{BASE}/onboarding/step", json={"step": 1, "onboarding_completed": True}, headers=headers
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(("skipped", "action"), [(False, "ONBOARDING_COMPLETED"), (True, "ONBOARDING_SKIPPED")])
async def test_complete_and_skip_set_flag_and_audit(
    client: AsyncClient, db_session: AsyncSession, skipped: bool, action: str
):
    headers = await _register_admin(client)
    await client.post(f"{BASE}/onboarding/step", json={"step": 1}, headers=headers)

    resp = await client.post(f"{BASE}/onboarding/complete", json={"skipped": skipped}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["completed"] is True
    # Finishing marks every step done; skipping keeps where the user stopped.
    assert body["current_step"] == (1 if skipped else 4)

    me = (await client.get(BASE, headers=headers)).json()
    assert me["onboarding_completed"] is True
    logged = (await db_session.execute(select(AuditLog).where(AuditLog.action == action))).scalars().all()
    assert len(logged) == 1


@pytest.mark.asyncio
async def test_admin_without_workspace_cannot_skip(client: AsyncClient, db_session: AsyncSession):
    _, headers = await _make_user(db_session, "gh@acme.io", role="admin", org_id=None)
    resp = await client.post(f"{BASE}/onboarding/complete", json={"skipped": True}, headers=headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_member_completing_tour_marks_checklist_item(client: AsyncClient, db_session: AsyncSession):
    org = await _make_org(db_session)
    _, headers = await _make_user(db_session, "dev@acme.io", role="member", org_id=org.id)

    body = (await client.post(f"{BASE}/onboarding/complete", json={}, headers=headers)).json()
    assert {i["id"]: i["done"] for i in body["checklist"]} == {"github_link": False, "tour": True}


@pytest.mark.asyncio
async def test_onboarding_requires_authentication(client: AsyncClient):
    assert (await client.get(f"{BASE}/onboarding")).status_code == 401
    assert (await client.post(f"{BASE}/onboarding/complete", json={})).status_code == 401


# --- Workspace (admin step 1) -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_workspace_creates_org_and_reissues_session_for_admin_without_org(
    client: AsyncClient, db_session: AsyncSession
):
    user, headers = await _make_user(db_session, "gh@acme.io", role="admin", org_id=None)

    resp = await client.post(
        f"{BASE}/onboarding/workspace",
        json={"organization_name": "  Initech  ", "tech_stack": ["python", "go", "python"], "review_preset": "strict_security"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["organization_created"] is True
    assert body["organization_name"] == "Initech"
    assert body["tech_stack"] == ["python", "go"]
    session = body["session"]
    assert session["organization_id"] == body["organization_id"]
    assert "revora_access_token" in resp.cookies

    # The re-issued token carries the new organization, so org-scoped endpoints work immediately.
    new_headers = {"Authorization": f"Bearer {session['access_token']}"}
    org = (await client.get("/api/v1/organizations/me", headers=new_headers)).json()
    assert org["name"] == "Initech"

    config = (
        await db_session.execute(
            select(ReviewConfiguration).where(
                ReviewConfiguration.organization_id == body["organization_id"],
                ReviewConfiguration.repository_id.is_(None),
            )
        )
    ).scalar_one()
    assert (config.rules_profile, config.strictness_level) == ("strict", "strict")
    assert json.loads(config.language_rules or "{}") == {"tech_stack": ["python", "go"], "preset": "strict_security"}


@pytest.mark.asyncio
async def test_workspace_renames_existing_org_and_updates_preset(client: AsyncClient, db_session: AsyncSession):
    headers = await _register_admin(client, org="Acme Corp")

    resp = await client.post(
        f"{BASE}/onboarding/workspace",
        json={"organization_name": "Acme Engineering", "review_preset": "high_speed"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["organization_created"] is False
    assert body["session"] is None
    org = (await client.get("/api/v1/organizations/me", headers=headers)).json()
    assert org["name"] == "Acme Engineering"
    config = (
        await db_session.execute(
            select(ReviewConfiguration).where(ReviewConfiguration.organization_id == body["organization_id"])
        )
    ).scalar_one()
    assert (config.rules_profile, config.strictness_level) == ("relaxed", "lenient")


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["member", "viewer"])
async def test_workspace_setup_is_admin_only(client: AsyncClient, db_session: AsyncSession, role: str):
    org = await _make_org(db_session)
    _, headers = await _make_user(db_session, f"{role}@acme.io", role=role, org_id=org.id)

    resp = await client.post(f"{BASE}/onboarding/workspace", json={"organization_name": "Hijack"}, headers=headers)
    assert resp.status_code == 403
    await db_session.refresh(org)
    assert org.name == "Acme"


@pytest.mark.asyncio
async def test_workspace_duplicate_org_name_conflicts(client: AsyncClient, db_session: AsyncSession):
    await _make_org(db_session, "Taken")
    _, headers = await _make_user(db_session, "gh@acme.io", role="admin", org_id=None)
    resp = await client.post(f"{BASE}/onboarding/workspace", json={"organization_name": "Taken"}, headers=headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"organization_name": "   "},
        {"organization_name": "x" * 101},
        {"organization_name": "Acme", "review_preset": "yolo"},
        {"organization_name": "Acme", "tech_stack": ["cobol"]},
    ],
)
async def test_workspace_rejects_invalid_input(client: AsyncClient, payload: dict):
    headers = await _register_admin(client)
    resp = await client.post(f"{BASE}/onboarding/workspace", json=payload, headers=headers)
    assert resp.status_code == 422


# --- Demo review ----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_demo_review_runs_static_engine_on_sample(client: AsyncClient, db_session: AsyncSession):
    org = await _make_org(db_session)
    _, headers = await _make_user(db_session, "dev@acme.io", role="member", org_id=org.id)

    resp = await client.post(f"{BASE}/onboarding/demo-review", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["is_sample"] is True
    assert body["filename"] == "app/users.py"
    assert "conn.execute(query, (username,))" in body["suggested_fix"]
    sql_injection = [
        f for f in body["result"]["findings"] if f["category"] == "security" and "SQL" in f["title"]
    ]
    assert sql_injection, body["result"]["findings"]
    assert sql_injection[0]["line_start"] == 5
    assert body["result"]["summary"]["provider_used"] == "deterministic-static-engine"


# --- GitHub link ----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_manual_github_link_is_stored_unverified(client: AsyncClient, db_session: AsyncSession):
    org = await _make_org(db_session)
    _, headers = await _make_user(db_session, "dev@acme.io", role="member", org_id=org.id)

    resp = await client.patch(f"{BASE}/github-link", json={"github_login": "@Octo-Cat"}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["github_login"] == "octo-cat"
    assert resp.json()["github_login_verified"] is False

    status = (await client.get(f"{BASE}/onboarding", headers=headers)).json()
    assert status["checklist"][0]["done"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("login", ["", "-octo", "octo-", "oc--to", "octo cat", "a" * 40, "octo/cat"])
async def test_github_link_rejects_invalid_logins(client: AsyncClient, db_session: AsyncSession, login: str):
    _, headers = await _make_user(db_session, "dev@acme.io")
    resp = await client.patch(f"{BASE}/github-link", json={"github_login": login}, headers=headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_github_link_conflicts_with_another_account(client: AsyncClient, db_session: AsyncSession):
    await _make_user(db_session, "first@acme.io", github_login="octocat")
    _, headers = await _make_user(db_session, "second@acme.io")
    resp = await client.patch(f"{BASE}/github-link", json={"github_login": "OctoCat"}, headers=headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_verified_github_link_cannot_be_changed_manually(client: AsyncClient, db_session: AsyncSession):
    _, headers = await _make_user(db_session, "dev@acme.io", github_login="octocat", github_login_verified=True)
    resp = await client.patch(f"{BASE}/github-link", json={"github_login": "someone-else"}, headers=headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_github_oauth_links_verified_login(db_session: AsyncSession):
    await AuthService(db_session).get_or_create_github_user(
        email="octo@acme.io", full_name="Octo", github_login="OctoCat"
    )
    user = (await db_session.execute(select(User).where(User.email == "octo@acme.io"))).scalar_one()
    assert (user.github_login, user.github_login_verified) == ("octocat", True)
    assert user.onboarding_completed is False


@pytest.mark.asyncio
async def test_github_oauth_reclaims_unverified_login_but_not_verified_one(db_session: AsyncSession):
    squatter, _ = await _make_user(db_session, "squatter@acme.io", github_login="octocat")
    service = AuthService(db_session)

    await service.get_or_create_github_user(email="octo@acme.io", github_login="octocat")
    owner = (await db_session.execute(select(User).where(User.email == "octo@acme.io"))).scalar_one()
    await db_session.refresh(squatter)
    assert (owner.github_login, owner.github_login_verified) == ("octocat", True)
    assert squatter.github_login is None

    # A second OAuth account presenting the same login cannot take a verified link.
    await service.get_or_create_github_user(email="other@acme.io", github_login="octocat")
    other = (await db_session.execute(select(User).where(User.email == "other@acme.io"))).scalar_one()
    assert other.github_login is None


@pytest.mark.asyncio
async def test_github_oauth_ignores_malformed_login(db_session: AsyncSession):
    await AuthService(db_session).get_or_create_github_user(email="x@acme.io", github_login="not a login")
    user = (await db_session.execute(select(User).where(User.email == "x@acme.io"))).scalar_one()
    assert user.github_login is None


# --- GitHub App install link ----------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("revora-app", "https://github.com/apps/revora-app/installations/new"),
        (None, None),
        ("bad slug/../x", None),
    ],
)
async def test_github_status_exposes_install_url(
    client: AsyncClient, auth_headers: dict, monkeypatch, slug: Optional[str], expected: Optional[str]
):
    monkeypatch.setattr(settings, "GITHUB_APP_SLUG", slug)
    resp = await client.get("/api/v1/integrations/github/status", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["install_url"] == expected


# --- Migration ------------------------------------------------------------------------------------


def test_migration_backfills_existing_users_as_onboarded(tmp_path, monkeypatch):
    db_file = tmp_path / "onboarding.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "0012_reconcile_schema_drift")

    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, email, hashed_password, role, is_active, is_superuser, created_at, updated_at) "
                    "VALUES ('u-old', 'old@acme.io', 'x', 'admin', 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
        command.upgrade(cfg, "head")
        with engine.begin() as conn:
            row = conn.execute(
                text("SELECT onboarding_completed, onboarding_step, github_login, github_login_verified FROM users")
            ).one()
            assert tuple(row) == (1, 0, None, 0)
            # Rows inserted after the upgrade take the server defaults: not onboarded yet.
            conn.execute(
                text(
                    "INSERT INTO users (id, email, hashed_password, role, is_active, is_superuser, created_at, updated_at) "
                    "VALUES ('u-new', 'new@acme.io', 'x', 'member', 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
            new_row = conn.execute(text("SELECT onboarding_completed FROM users WHERE id = 'u-new'")).one()
            assert new_row[0] == 0

        command.downgrade(cfg, "0012_reconcile_schema_drift")
        with engine.connect() as conn:
            cols = {r[1] for r in conn.execute(text("PRAGMA table_info(users)"))}
            assert "onboarding_completed" not in cols and "github_login" not in cols
    finally:
        engine.dispose()
