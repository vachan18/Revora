"""Onboarding Pydantic Schemas (Issue #145)."""

import re
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.review_engine.schemas import ReviewEngineResult
from app.schemas.auth import TokenResponse

OnboardingFlow = Literal["admin", "member"]
ReviewPreset = Literal["strict_security", "standard", "high_speed"]

ADMIN_TOTAL_STEPS = 4  # workspace, AI provider, GitHub, demo PR
MEMBER_TOTAL_STEPS = 3  # organization context, GitHub link, tour

# GitHub usernames: 1-39 alphanumerics or single hyphens, not starting or ending with a hyphen.
GITHUB_LOGIN_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")


class TechStack(str, Enum):
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    JAVASCRIPT = "javascript"
    GO = "go"
    JAVA = "java"
    RUST = "rust"
    RUBY = "ruby"
    CSHARP = "csharp"
    PHP = "php"
    KOTLIN = "kotlin"


class OnboardingChecklistItem(BaseModel):
    id: str
    label: str
    done: bool
    href: str


class OnboardingStatus(BaseModel):
    flow: OnboardingFlow
    completed: bool
    current_step: int
    total_steps: int
    needs_workspace: bool
    checklist: List[OnboardingChecklistItem]
    checklist_complete: bool


class OnboardingStepUpdate(BaseModel):
    step: int = Field(..., ge=0)

    model_config = ConfigDict(extra="forbid")


class OnboardingComplete(BaseModel):
    skipped: bool = False

    model_config = ConfigDict(extra="forbid")


class WorkspaceSetup(BaseModel):
    organization_name: str = Field(..., min_length=1, max_length=100)
    tech_stack: List[TechStack] = Field(default_factory=list, max_length=10)
    review_preset: ReviewPreset = "standard"

    model_config = ConfigDict(extra="forbid")

    @field_validator("organization_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Organization name must not be blank.")
        return v

    @field_validator("tech_stack")
    @classmethod
    def dedupe_stack(cls, v: List[TechStack]) -> List[TechStack]:
        return list(dict.fromkeys(v))


class WorkspaceSetupResult(BaseModel):
    organization_id: str
    organization_name: str
    review_preset: ReviewPreset
    tech_stack: List[TechStack]
    # True when this call created the organization. The JWT carries the organization id, so a new
    # session is issued (and the auth cookies are re-set) only in that case.
    organization_created: bool
    session: Optional[TokenResponse] = None


class GithubLinkRequest(BaseModel):
    github_login: str = Field(..., min_length=1, max_length=39)

    model_config = ConfigDict(extra="forbid")

    @field_validator("github_login")
    @classmethod
    def validate_login(cls, v: str) -> str:
        v = v.strip().removeprefix("@")
        if not GITHUB_LOGIN_PATTERN.fullmatch(v):
            raise ValueError("Enter a valid GitHub username (letters, numbers and single hyphens, up to 39 characters).")
        return v.lower()


class DemoReviewResult(BaseModel):
    filename: str
    diff_text: str
    result: ReviewEngineResult
    suggested_fix: str
    is_sample: Literal[True] = True
