from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import User, UserSession


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_email(self, email: str) -> User | None:
        return await self._session.scalar(select(User).where(User.email == email))

    async def add(self, user: User) -> None:
        self._session.add(user)
        await self._session.commit()


class UserSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_token_hash(self, token_hash: str) -> UserSession | None:
        return await self._session.scalar(
            select(UserSession)
            .where(UserSession.token_hash == token_hash)
            .options(joinedload(UserSession.user))
        )

    async def add(self, user_session: UserSession) -> None:
        self._session.add(user_session)
        await self._session.commit()

    async def save(self) -> None:
        await self._session.commit()

    async def delete(self, user_session: UserSession) -> None:
        await self._session.delete(user_session)
        await self._session.commit()

    async def delete_expired(self, user_id: int, now: datetime) -> None:
        await self._session.execute(
            delete(UserSession).where(UserSession.user_id == user_id, UserSession.expires_at <= now)
        )
