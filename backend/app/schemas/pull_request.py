"""Pull Request Pydantic Schemas."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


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


class PullRequestCreate(PullRequestBase):
    repository_id: str
    github_pr_id: Optional[int] = None
    created_in_github_at: Optional[datetime] = None


class PullRequestUpdate(BaseModel):
    title: Optional[str] = None
    state: Optional[str] = None
    head_sha: Optional[str] = None
    base_sha: Optional[str] = None


class PullRequestRead(PullRequestBase):
    id: str
    repository_id: str
    github_pr_id: Optional[int] = None
    created_in_github_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

