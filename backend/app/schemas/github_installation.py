"""GitHub Installation Pydantic Schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class InstallationBase(BaseModel):
    installation_id: int
    account_login: str
    account_type: str = "Organization"
    repository_selection: str = "all"
    is_active: bool = True


class InstallationCreate(InstallationBase):
    organization_id: str
    access_tokens_url: Optional[str] = None


class InstallationRead(InstallationBase):
    id: str
    organization_id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

