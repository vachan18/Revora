"""User Pydantic Schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: str = "member"
    is_active: bool = True


AssignableRole = Literal["admin", "member", "viewer"]


class UserCreate(UserBase):
    password: str
    role: AssignableRole = "member"
    organization_id: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[AssignableRole] = None
    is_active: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


class UserRead(UserBase):
    id: str
    organization_id: Optional[str] = None
    onboarding_completed: bool = False
    onboarding_step: int = 0
    github_login: Optional[str] = None
    github_login_verified: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
