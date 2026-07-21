from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Role, User
from app.schemas.auth import UserRegisterRequest


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).options(selectinload(User.role)).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: str) -> User | None:
        result = await self.session.execute(select(User).options(selectinload(User.role)).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def create(self, payload: UserRegisterRequest, password_hash: str, role_name: str) -> User:
        role = await self.session.scalar(select(Role).where(Role.name == role_name))
        if role is None:
            role = Role(id=uuid4(), name=role_name)
            self.session.add(role)

        user = User(
            id=uuid4(),
            role_id=role.id,
            first_name=payload.first_name,
            last_name=payload.last_name,
            email=str(payload.email),
            phone=payload.phone,
            password_hash=password_hash,
            is_active=True,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user
