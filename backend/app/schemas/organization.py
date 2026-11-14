"""Organization Pydantic Schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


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
