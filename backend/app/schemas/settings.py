"""Settings and Configuration Pydantic Schemas."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ReviewConfigurationUpdate(BaseModel):
    auto_review_enabled: Optional[bool] = None
    rules_profile: Optional[str] = Field(None, description="strict, balanced, relaxed")
    min_severity_to_comment: Optional[str] = Field(None, description="critical, high, medium, low, info")
    ignore_paths: Optional[str] = None
    max_files_limit: Optional[int] = None
    custom_instructions: Optional[str] = None


class ReviewConfigurationRead(BaseModel):
    id: str
    repository_id: str
    auto_review_enabled: bool
    rules_profile: str
    min_severity_to_comment: str
    ignore_paths: Optional[str] = None
    max_files_limit: int
    custom_instructions: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIProviderCreate(BaseModel):
    provider_name: str = Field(..., description="gemini, openai, anthropic, custom")
    model_name: str
    api_key: str
    api_base_url: Optional[str] = None
    is_default: bool = False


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
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

