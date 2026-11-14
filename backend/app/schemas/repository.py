"""Repository Pydantic Schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class RepositoryBase(BaseModel):
    name: str
    full_name: str
    owner_login: str
    is_private: bool = False
    default_branch: str = "main"
    is_active: bool = True


class RepositoryCreate(RepositoryBase):
    github_repo_id: int
    organization_id: str
    installation_id: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class RepositoryUpdate(BaseModel):
    is_active: Optional[bool] = None
    default_branch: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class RepositoryRead(RepositoryBase):
    id: str
    github_repo_id: int
    organization_id: str
    installation_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
