"""User Management Service."""

from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import get_password_hash
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)

    async def get_by_id(self, user_id: str) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", user_id)
        return user

    async def create_user(self, data: UserCreate) -> User:
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise ConflictError(f"User with email '{data.email}' already exists.")

        user = User(
            email=data.email.lower(),
            hashed_password=get_password_hash(data.password),
            full_name=data.full_name,
            role=data.role,
            is_active=data.is_active,
            organization_id=data.organization_id,
        )
        return await self.user_repo.create(user)

    async def update_user(self, user_id: str, data: UserUpdate) -> User:
        user = await self.get_by_id(user_id)
        if data.full_name is not None:
            user.full_name = data.full_name
        if data.role is not None:
            user.role = data.role
        if data.is_active is not None:
            user.is_active = data.is_active
        return await self.user_repo.update(user)

    async def list_users(
        self, organization_id: Optional[str] = None, skip: int = 0, limit: int = 20
    ) -> Tuple[List[User], int]:
        filters = {}
        if organization_id:
            filters["organization_id"] = organization_id
        return await self.user_repo.list(skip=skip, limit=limit, **filters)

