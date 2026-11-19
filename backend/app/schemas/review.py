"""Review and Review Job Pydantic Schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.schemas.finding import FindingRead


class ReviewCreate(BaseModel):
    pull_request_id: str
    repository_id: str
    commit_sha: str
    triggered_by_user_id: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class ReviewJobRead(BaseModel):
    id: str
    repository_id: str
    pull_request_id: str
    review_id: Optional[str] = None
    celery_task_id: Optional[str] = None
    status: str
    attempt_count: int
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReviewRead(BaseModel):
    id: str
    pull_request_id: str
    repository_id: str
    triggered_by_user_id: Optional[str] = None
    commit_sha: str
    status: str
    conclusion: Optional[str] = None
    summary: Optional[str] = None
    github_review_id: Optional[int] = None
    duration_ms: Optional[int] = None
    total_findings: int
    critical_findings: int
    high_findings: int
    created_at: datetime
    updated_at: datetime
    findings: Optional[List[FindingRead]] = None

    model_config = ConfigDict(from_attributes=True)


class StreamTicketResponse(BaseModel):
    ticket: str
    expires_in: int
    review_id: str


class AnalyzeDiffRequest(BaseModel):
    diff_text: str
    commit_sha: Optional[str] = "HEAD"
    repository_id: Optional[str] = None
    pull_request_id: Optional[str] = None
    provider: Optional[str] = None
    model_name: Optional[str] = None

    model_config = ConfigDict(extra="forbid")
