"""Review and Review Job Pydantic Schemas."""

import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings
from app.schemas.finding import FindingRead

_DIFF_GIT_HEADER = re.compile(r"^diff --git ", re.MULTILINE)
_NEW_FILE_HEADER = re.compile(r"^\+\+\+ ", re.MULTILINE)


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
    review_scope: Optional[str] = None  # full, incremental (null for reviews before #115)
    base_commit_sha: Optional[str] = None
    new_findings_count: int = 0
    recurring_findings_count: int = 0
    resolved_findings_count: int = 0
    reopened_findings_count: int = 0
    created_at: datetime
    updated_at: datetime
    findings: Optional[List[FindingRead]] = None

    model_config = ConfigDict(from_attributes=True)


class StreamTicketResponse(BaseModel):
    ticket: str
    expires_in: int
    review_id: str


class AnalyzeDiffRequest(BaseModel):
    diff_text: str = Field(..., min_length=1, max_length=settings.MAX_DIFF_BYTES)
    commit_sha: Optional[str] = Field("HEAD", max_length=64)
    repository_id: Optional[str] = Field(None, max_length=64)
    pull_request_id: Optional[str] = Field(None, max_length=64)
    provider: Optional[str] = Field(None, max_length=100)
    model_name: Optional[str] = Field(None, max_length=100)

    model_config = ConfigDict(extra="forbid")

    @field_validator("diff_text")
    @classmethod
    def enforce_diff_bounds(cls, value: str) -> str:
        """Bound diff byte size, line count and file count (Issue #106)."""
        size = len(value.encode("utf-8"))
        if size > settings.MAX_DIFF_BYTES:
            raise ValueError(f"diff_text is {size} bytes; the maximum is {settings.MAX_DIFF_BYTES}.")
        lines = value.count("\n") + 1
        if lines > settings.MAX_DIFF_LINES:
            raise ValueError(f"diff_text has {lines} lines; the maximum is {settings.MAX_DIFF_LINES}.")
        files = max(len(_DIFF_GIT_HEADER.findall(value)), len(_NEW_FILE_HEADER.findall(value)))
        if files > settings.MAX_DIFF_FILES:
            raise ValueError(f"diff_text touches {files} files; the maximum is {settings.MAX_DIFF_FILES}.")
        return value
