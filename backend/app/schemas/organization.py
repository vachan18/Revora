"""Organization Pydantic Schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrganizationBase(BaseModel):
    name: str
    slug: str
    billing_plan: str = "free"
    is_active: bool = True


class OrganizationCreate(OrganizationBase):
    model_config = ConfigDict(extra="forbid")


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    billing_plan: Optional[str] = None
    is_active: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


class OrganizationRead(OrganizationBase):
    id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationUsageRead(BaseModel):
    organization_id: str
    billing_plan: str
    active_repositories_count: int
    repository_limit: int
    seats_used: int
    seats_limit: int
    reviews_count_total: int
    reviews_count_this_month: int
    monthly_review_quota: int
    quota_exceeded: bool

    model_config = ConfigDict(from_attributes=True)


class OrganizationMemberRead(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationMemberUpdate(BaseModel):
    role: str = Field(..., pattern="^(admin|member|viewer)$")

    model_config = ConfigDict(extra="forbid")


class OrganizationInvitationCreate(BaseModel):
    email: EmailStr
    role: str = Field(default="member", pattern="^(admin|member|viewer)$")

    model_config = ConfigDict(extra="forbid")


class OrganizationInvitationRead(BaseModel):
    id: str
    organization_id: str
    email: str
    role: str
    status: str
    token: str
    expires_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationPolicyRead(BaseModel):
    organization_id: str
    enforce_pr_reviews: bool = True
    require_fix_approval: bool = True
    minimum_severity_to_block: str = "critical"
    allowed_ai_providers: List[str] = Field(default_factory=lambda: ["gemini", "anthropic", "openai", "groq", "ollama"])
    max_diff_size_kb: int = 1000

    model_config = ConfigDict(from_attributes=True)


class OrganizationPolicyUpdate(BaseModel):
    enforce_pr_reviews: Optional[bool] = None
    require_fix_approval: Optional[bool] = None
    minimum_severity_to_block: Optional[str] = Field(None, pattern="^(critical|high|medium|low|info)$")
    allowed_ai_providers: Optional[List[str]] = None
    max_diff_size_kb: Optional[int] = Field(None, ge=50, le=50000)

    model_config = ConfigDict(extra="forbid")
