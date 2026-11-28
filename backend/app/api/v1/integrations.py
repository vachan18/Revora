"""GitHub Integration API Router."""

import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_rate_limit, get_current_session, require_role, verify_repository_access
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import Role
from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.schemas.auth import UserSession
from app.schemas.github_installation import InstallationRead
from app.schemas.integration import (
    GitHubStatusResponse,
    GitHubSyncRequest,
    GitHubSyncResponse,
    PullRequestDiffResponse,
)
from app.schemas.pull_request import PullRequestRead
from app.schemas.repository import RepositoryRead

# GitHub App slugs are lowercase alphanumerics and hyphens; anything else is a misconfiguration, not a URL to build.
_APP_SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$")


def github_app_install_url() -> Optional[str]:
    """Install link for the configured GitHub App, or None when the slug is unset or malformed."""
    slug = (settings.GITHUB_APP_SLUG or "").strip().lower()
    if not slug or not _APP_SLUG_PATTERN.fullmatch(slug):
        return None
    return f"https://github.com/apps/{slug}/installations/new"


router = APIRouter(prefix="/integrations/github", tags=["GitHub Integration"], dependencies=[Depends(check_rate_limit)])


@router.get("/status", response_model=GitHubStatusResponse, status_code=status.HTTP_200_OK)
async def get_github_integration_status(
    current_session: UserSession = Depends(get_current_session),
) -> GitHubStatusResponse:
    """Check configuration and connectivity status of the GitHub App integration."""
    is_configured = bool(settings.GITHUB_APP_ID and github_service._load_private_key())
    msg = "GitHub App is fully configured and ready." if is_configured else "GitHub App credentials are missing or incomplete."
    return GitHubStatusResponse(
        configured=is_configured,
        app_id=settings.GITHUB_APP_ID,
        webhook_configured=bool(settings.GITHUB_WEBHOOK_SECRET),
        message=msg,
        install_url=github_app_install_url(),
    )


@router.get("/installations", response_model=List[InstallationRead], status_code=status.HTTP_200_OK)
async def list_installations(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[InstallationRead]:
    """List active GitHub App installations for the organization."""
    # Tenant isolation: a caller without an organization owns no installations.
    if not current_session.organization_id:
        return []
    query = select(GitHubInstallation).where(
        GitHubInstallation.is_active.is_(True),
        GitHubInstallation.organization_id == current_session.organization_id,
    )

    res = await db.execute(query)
    installations = res.scalars().all()
    return [InstallationRead.model_validate(inst) for inst in installations]


@router.post("/sync", response_model=GitHubSyncResponse, status_code=status.HTTP_200_OK)
async def sync_installation_repositories(
    payload: GitHubSyncRequest,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> GitHubSyncResponse:
    """Fetch repositories from GitHub for an installation and upsert them locally."""
    # Verify installation exists in DB
    stmt = select(GitHubInstallation).where(GitHubInstallation.installation_id == payload.installation_id)
    res = await db.execute(stmt)
    installation = res.scalar_one_or_none()

    # Another tenant's installation is reported exactly like a missing one, so ids cannot be probed.
    if (
        not installation
        or not current_session.organization_id
        or installation.organization_id != current_session.organization_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Installation ID {payload.installation_id} not registered in REVORA",
        )

    # Fetch accessible repos from GitHub
    gh_repos = await github_service.get_installation_repositories(payload.installation_id)

    synced: List[Repository] = []
    for r in gh_repos:
        repo_gh_id = r["id"]
        full_name = r["full_name"]
        repo_name = r["name"]
        owner_login = r.get("owner", {}).get("login", installation.account_login)
        is_private = r.get("private", False)
        default_branch = r.get("default_branch", "main")

        r_stmt = select(Repository).where(Repository.github_repo_id == repo_gh_id)
        r_res = await db.execute(r_stmt)
        existing = r_res.scalar_one_or_none()

        if existing:
            existing.full_name = full_name
            existing.name = repo_name
            existing.owner_login = owner_login
            existing.is_private = is_private
            existing.default_branch = default_branch
            existing.installation_id = installation.id
            existing.is_active = True
            synced.append(existing)
        else:
            new_repo = Repository(
                github_repo_id=repo_gh_id,
                organization_id=installation.organization_id,
                installation_id=installation.id,
                name=repo_name,
                full_name=full_name,
                owner_login=owner_login,
                is_private=is_private,
                default_branch=default_branch,
                is_active=True,
            )
            db.add(new_repo)
            synced.append(new_repo)

    await db.commit()
    for repo in synced:
        await db.refresh(repo)

    return GitHubSyncResponse(
        installation_id=payload.installation_id,
        synced_count=len(synced),
        repositories=[RepositoryRead.model_validate(r) for r in synced],
    )


@router.get("/repositories/{repo_id}/pull-requests", response_model=List[PullRequestRead], status_code=status.HTTP_200_OK)
async def fetch_and_sync_repository_prs(
    repo_id: str,
    state: str = Query("open", pattern="^(open|closed|all)$"),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[PullRequestRead]:
    """Retrieve pull requests from GitHub and synchronize to local database."""
    repo = await verify_repository_access(repo_id, current_session, db)

    if not repo.installation_id:
        # Fall back to local DB PRs
        pr_stmt = select(PullRequest).where(PullRequest.repository_id == repo.id)
        if state != "all":
            pr_stmt = pr_stmt.where(PullRequest.state == state)
        pr_res = await db.execute(pr_stmt)
        return [PullRequestRead.model_validate(pr) for pr in pr_res.scalars().all()]

    # Fetch installation
    i_stmt = select(GitHubInstallation).where(GitHubInstallation.id == repo.installation_id)
    i_res = await db.execute(i_stmt)
    installation = i_res.scalar_one_or_none()

    if not installation:
        raise NotFoundError("GitHubInstallation", repo.installation_id)

    # Fetch live from GitHub
    gh_prs = await github_service.get_pull_requests(
        installation.installation_id, repo.owner_login, repo.name, state=state
    )

    synced_prs: List[PullRequest] = []
    for p in gh_prs:
        pr_number = p["number"]
        pr_stmt = select(PullRequest).where(
            PullRequest.repository_id == repo.id,
            PullRequest.pr_number == pr_number,
        )
        pr_res = await db.execute(pr_stmt)
        existing = pr_res.scalar_one_or_none()

        pr_state = "closed" if p.get("state") == "closed" else "open"
        if p.get("merged_at"):
            pr_state = "merged"

        if existing:
            existing.title = p.get("title", "")
            existing.state = pr_state
            existing.head_sha = p.get("head", {}).get("sha", existing.head_sha)
            existing.base_sha = p.get("base", {}).get("sha", existing.base_sha)
            existing.source_branch = p.get("head", {}).get("ref", existing.source_branch)
            existing.target_branch = p.get("base", {}).get("ref", existing.target_branch)
            existing.diff_url = p.get("diff_url")
            synced_prs.append(existing)
        else:
            new_pr = PullRequest(
                repository_id=repo.id,
                github_pr_id=p.get("id"),
                pr_number=pr_number,
                title=p.get("title", ""),
                author_login=p.get("user", {}).get("login", "unknown"),
                source_branch=p.get("head", {}).get("ref", "unknown"),
                target_branch=p.get("base", {}).get("ref", "main"),
                state=pr_state,
                head_sha=p.get("head", {}).get("sha", "0" * 40),
                base_sha=p.get("base", {}).get("sha", "0" * 40),
                diff_url=p.get("diff_url"),
            )
            db.add(new_pr)
            synced_prs.append(new_pr)

    await db.commit()
    for pr in synced_prs:
        await db.refresh(pr)

    return [PullRequestRead.model_validate(pr) for pr in synced_prs]


@router.get("/repositories/{repo_id}/pull-requests/{pr_number}/diff", response_model=PullRequestDiffResponse, status_code=status.HTTP_200_OK)
async def get_pull_request_diff(
    repo_id: str,
    pr_number: int,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PullRequestDiffResponse:
    """Fetch the raw unified git diff for a pull request."""
    repo = await verify_repository_access(repo_id, current_session, db)
    if not repo.installation_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository is not connected to a GitHub App installation.",
        )

    i_stmt = select(GitHubInstallation).where(GitHubInstallation.id == repo.installation_id)
    i_res = await db.execute(i_stmt)
    installation = i_res.scalar_one_or_none()
    if not installation:
        raise NotFoundError("GitHubInstallation", repo.installation_id)

    diff_text = await github_service.get_pull_request_diff(
        installation.installation_id, repo.owner_login, repo.name, pr_number
    )
    return PullRequestDiffResponse(
        repository_id=repo_id,
        pr_number=pr_number,
        diff=diff_text,
    )


@router.get("/repositories/{repo_id}/pull-requests/{pr_number}/files", status_code=status.HTTP_200_OK)
async def get_pull_request_files(
    repo_id: str,
    pr_number: int,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Fetch changed files list for a pull request."""
    repo = await verify_repository_access(repo_id, current_session, db)
    if not repo.installation_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository is not connected to a GitHub App installation.",
        )

    i_stmt = select(GitHubInstallation).where(GitHubInstallation.id == repo.installation_id)
    i_res = await db.execute(i_stmt)
    installation = i_res.scalar_one_or_none()
    if not installation:
        raise NotFoundError("GitHubInstallation", repo.installation_id)

    return await github_service.get_pull_request_files(
        installation.installation_id, repo.owner_login, repo.name, pr_number
    )
