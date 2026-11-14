"""Pydantic Schemas for AI Fix Suggestions & Patch Proposals (Phase 7.3)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class FixProposalCreate(BaseModel):
    finding_id: str
    custom_instructions: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class FixProposalReviewRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$")  # approve or reject
    review_notes: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class FixProposalRead(BaseModel):
    id: str
    finding_id: str
    repository_id: str
    pull_request_id: Optional[str] = None
    file_path: str
    original_snippet: str
    proposed_snippet: str
    diff_patch: str
    explanation: str
    potential_side_effects: str
    status: str  # pending, approved, rejected, applied
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    review_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApplyFixResult(BaseModel):
    proposal_id: str
    status: str
    message: str
    applied_at: datetime
