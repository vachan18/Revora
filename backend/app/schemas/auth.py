"""Authentication Pydantic Schemas."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = Field(None, max_length=255)
    # Bounded by organizations.slug (String(100)); blank means "no organization yet" (join later by invitation).
    organization_name: Optional[str] = Field(None, max_length=100)

    model_config = ConfigDict(extra="forbid")

    @field_validator("organization_name")
    @classmethod
    def _blank_organization_is_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Organization name must be at least 2 characters.")
        return v


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in_seconds: int
    user_id: str
    email: str
    role: str
    organization_id: Optional[str] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class UserSession(BaseModel):
    user_id: str
    email: str
    role: str
    organization_id: Optional[str] = None


class OAuthExchangeRequest(BaseModel):
    code: str = Field(..., min_length=16, description="Short-lived one-time OAuth handoff code.")

    model_config = ConfigDict(extra="forbid")
