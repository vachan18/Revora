"""Pydantic Schemas for AI Test Generation Engine (Phase 7.4)."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TestGenerateRequest(BaseModel):
    framework: Optional[str] = "pytest"  # pytest, vitest, jest
    target_files: Optional[List[str]] = None
    include_security_tests: bool = True
    include_edge_cases: bool = True

    model_config = ConfigDict(extra="forbid")


class TestReviewRequest(BaseModel):
    action: str = Field(..., pattern="^(accept|reject)$")  # accept or reject
    feedback_notes: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class TestSuggestionRead(BaseModel):
    id: str
    repository_id: str
    pull_request_id: str
    review_id: Optional[str] = None
    target_file: str
    target_function: str
    framework: str
    test_code: str
    edge_cases_description: str
    security_considerations: Optional[str] = None
    review_status: str  # draft, reviewed, accepted, rejected
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    feedback_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
