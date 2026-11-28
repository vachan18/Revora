"""GitHub Integration Pydantic Schemas."""

from typing import List, Optional

from pydantic import BaseModel

from app.schemas.repository import RepositoryRead


class GitHubStatusResponse(BaseModel):
    configured: bool
    app_id: Optional[int] = None
    webhook_configured: bool = False
    message: str
    install_url: Optional[str] = None


class GitHubSyncRequest(BaseModel):
    installation_id: int


class GitHubSyncResponse(BaseModel):
    installation_id: int
    synced_count: int
    repositories: List[RepositoryRead]


class PullRequestDiffResponse(BaseModel):
    repository_id: str
    pr_number: int
    diff: str
