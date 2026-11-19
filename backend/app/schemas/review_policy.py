"""Review Policy and Inheritance Schemas (Issue #116)."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

VALID_PROVIDERS = {"gemini", "openai", "anthropic", "groq", "custom"}
VALID_SEVERITIES = {"critical", "high", "medium", "low", "info"}
VALID_PROFILES = {"strict", "balanced", "relaxed"}


class ReviewPolicyUpdate(BaseModel):
    provider: Optional[str] = Field(None, description="Primary AI provider (gemini, openai, anthropic, groq, custom)")
    model_name: Optional[str] = Field(None, description="Specific AI model name")
    severity_threshold: Optional[str] = Field(None, description="critical, high, medium, low, info")
    ignore_patterns: Optional[List[str]] = Field(None, description="Glob paths to ignore during review")
    max_diff_size_kb: Optional[int] = Field(None, ge=10, le=50000, description="Max diff payload size in KB (10-50,000)")
    max_files_limit: Optional[int] = Field(None, ge=1, le=500, description="Max files to analyze (1-500)")
    auto_suggest_fixes: Optional[bool] = Field(None, description="Enable automated fix generation")
    generate_unit_tests: Optional[bool] = Field(None, description="Enable automated unit test generation")
    rules_profile: Optional[str] = Field(None, description="strict, balanced, relaxed")
    auto_review_enabled: Optional[bool] = Field(None, description="Enable automatic review on PR open/synchronize")
    custom_instructions: Optional[str] = Field(None, description="Custom prompt instructions for the AI reviewer")

    model_config = ConfigDict(extra="forbid")

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            norm = v.strip().lower()
            if norm not in VALID_PROVIDERS:
                raise ValueError(f"Invalid provider '{v}'. Must be one of: {', '.join(sorted(VALID_PROVIDERS))}")
            return norm
        return v

    @field_validator("severity_threshold")
    @classmethod
    def validate_severity(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            norm = v.strip().lower()
            if norm not in VALID_SEVERITIES:
                raise ValueError(f"Invalid severity_threshold '{v}'. Must be one of: {', '.join(sorted(VALID_SEVERITIES))}")
            return norm
        return v

    @field_validator("rules_profile")
    @classmethod
    def validate_rules_profile(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            norm = v.strip().lower()
            if norm not in VALID_PROFILES:
                raise ValueError(f"Invalid rules_profile '{v}'. Must be one of: {', '.join(sorted(VALID_PROFILES))}")
            return norm
        return v

    @field_validator("ignore_patterns")
    @classmethod
    def validate_ignore_patterns(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            cleaned: List[str] = []
            for pattern in v:
                p = pattern.strip()
                if not p:
                    continue
                if len(p) > 255:
                    raise ValueError(f"Ignore pattern '{p[:30]}...' exceeds maximum length of 255 characters")
                cleaned.append(p)
            return cleaned
        return v


class PolicyAuditHistoryItem(BaseModel):
    id: str
    action: str
    version: int
    actor_id: Optional[str] = None
    actor_email: Optional[str] = None
    actor_name: Optional[str] = None
    changes: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EffectivePolicyResponse(BaseModel):
    repository_id: str
    organization_id: Optional[str] = None
    version: int
    effective_policy: Dict[str, Any]
    sources: Dict[str, str]  # maps field_name -> "repository" | "organization" | "system_default"
    repository_overrides: Dict[str, Any]
    organization_baseline: Dict[str, Any]
    updated_at: datetime
    updated_by: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
