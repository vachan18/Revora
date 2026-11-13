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


class FindingCreate(FindingBase):
    review_id: str
    repository_id: str


class FindingUpdate(BaseModel):
    is_resolved: Optional[bool] = None


class FindingRead(FindingBase):
    id: str
    review_id: str
    repository_id: str
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

