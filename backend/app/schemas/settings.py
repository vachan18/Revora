"""Settings and Configuration Pydantic Schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import validate_url_ssrf_safe


class ReviewConfigurationUpdate(BaseModel):
    auto_review_enabled: Optional[bool] = None
    publish_comments_enabled: Optional[bool] = None
    rules_profile: Optional[str] = Field(None, description="strict, balanced, relaxed")
    min_severity_to_comment: Optional[str] = Field(None, description="critical, high, medium, low, info")
    ignore_paths: Optional[str] = None
    max_files_limit: Optional[int] = None
    custom_instructions: Optional[str] = None
    enabled_categories: Optional[str] = Field(None, description="comma-separated list of enabled review categories")
    ai_providers: Optional[str] = Field(None, description="comma-separated list of enabled AI providers")
    language_rules: Optional[str] = Field(None, description="JSON string of language-specific rules")
    strictness_level: Optional[str] = Field(None, description="lenient, balanced, strict")

    model_config = ConfigDict(extra="forbid")


class ReviewConfigurationRead(BaseModel):
    id: str
    repository_id: str
    auto_review_enabled: bool
    publish_comments_enabled: bool = True
    rules_profile: str
    min_severity_to_comment: str
    ignore_paths: Optional[str] = None
    max_files_limit: int
    custom_instructions: Optional[str] = None
    enabled_categories: Optional[str] = "security,performance,architecture,bug,code_quality"
    ai_providers: Optional[str] = "gemini"
    language_rules: Optional[str] = None
    strictness_level: str = "balanced"
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIProviderCreate(BaseModel):
    provider_name: str = Field(..., description="gemini, openai, anthropic, custom")
    model_name: str
    api_key: str
    api_base_url: Optional[str] = None
    is_default: bool = False

    model_config = ConfigDict(extra="forbid")

    @field_validator("api_base_url")
    @classmethod
    def validate_api_base_url(cls, v: Optional[str]) -> Optional[str]:
        if v:
            validate_url_ssrf_safe(v)
        return v


class AIProviderRead(BaseModel):
    id: str
    organization_id: Optional[str] = None
    provider_name: str
    model_name: str
    api_base_url: Optional[str] = None
    masked_api_key: str
    is_active: bool
    is_default: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIProviderTestResult(BaseModel):
    id: str
    provider_name: str
    model_name: str
    healthy: bool
    message: str
