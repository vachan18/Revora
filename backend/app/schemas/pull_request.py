"""Pull Request Pydantic Schemas."""

from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.security import validate_url_ssrf_safe


class PullRequestFileRead(BaseModel):
    id: str
    filename: str
    status: str
    additions: int
    deletions: int
    changes: int
    blob_url: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PullRequestBase(BaseModel):
    pr_number: int
    title: str
    author_login: str
    source_branch: str
    target_branch: str
    state: str = "open"
    head_sha: str
    base_sha: str
    diff_url: Optional[str] = None

    @field_validator("diff_url")
    @classmethod
    def validate_diff_url(cls, v: Optional[str]) -> Optional[str]:
        if v:
            parsed = urlparse(v)
            hostname = (parsed.hostname or "").lower()
            if parsed.scheme == "https" and (hostname == "github.com" or hostname.endswith(".github.com")):
                return v
            validate_url_ssrf_safe(v)
        return v


class PullRequestCreate(PullRequestBase):
    repository_id: str
    github_pr_id: Optional[int] = None
    created_in_github_at: Optional[datetime] = None

    model_config = ConfigDict(extra="forbid")


class PullRequestUpdate(BaseModel):
    title: Optional[str] = None
    state: Optional[str] = None
    head_sha: Optional[str] = None
    base_sha: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class PullRequestRead(PullRequestBase):
    id: str
    repository_id: str
    github_pr_id: Optional[int] = None
    created_in_github_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
