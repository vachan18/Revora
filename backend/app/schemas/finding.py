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

    model_config = ConfigDict(from_attributes=True)
