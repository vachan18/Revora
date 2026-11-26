"""Review Finding Pydantic Schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class FindingBase(BaseModel):
    file_path: str
    line_start: int
    line_end: int
    severity: str = Field(..., description="critical, high, medium, low, info")
    category: str = Field(..., description="security, performance, architecture, code_quality")
    title: str
    message: str
    remediation_snippet: Optional[str] = None
    confidence_score: float = 1.0
    source: str = "static"
    rule_id: Optional[str] = None
    cwe_id: Optional[str] = None
    owasp_category: Optional[str] = None
    finding_status: str = "open"  # open, confirmed, dismissed_false_positive, resolved, provisional
    dismissal_reason: Optional[str] = None


class FindingCreate(FindingBase):
    review_id: str
    repository_id: str

    model_config = ConfigDict(extra="forbid")


class FindingUpdate(BaseModel):
    is_resolved: Optional[bool] = None
    finding_status: Optional[str] = None
    dismissal_reason: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class FindingDismissRequest(BaseModel):
    dismissal_reason: str = Field(..., min_length=3, description="Reason for dismissing finding as false positive or accepted risk")

    model_config = ConfigDict(extra="forbid")


class FindingRead(FindingBase):
    id: str
    review_id: str
    repository_id: str
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    # Incremental re-review lifecycle (Issue #115)
    identity_id: Optional[str] = None
    fingerprint: Optional[str] = None
    occurrence_state: Optional[str] = Field(
        default=None, description="new, recurring, reopened, suppressed, carried (null for legacy reviews)"
    )

    model_config = ConfigDict(from_attributes=True)


class FindingIdentityRead(BaseModel):
    """A finding tracked across pushes of one pull request."""

    id: str
    pull_request_id: str
    status: str = Field(..., description="open, resolved, suppressed")
    file_path: str
    line_start: int
    line_end: int
    category: str
    severity: str
    title: str
    first_seen_commit_sha: Optional[str] = None
    last_seen_commit_sha: Optional[str] = None
    resolved_commit_sha: Optional[str] = None
    resolved_at: Optional[datetime] = None
    reopened_count: int = 0

    model_config = ConfigDict(from_attributes=True)
