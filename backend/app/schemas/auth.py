"""Authentication Pydantic Schemas."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None
    organization_name: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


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
