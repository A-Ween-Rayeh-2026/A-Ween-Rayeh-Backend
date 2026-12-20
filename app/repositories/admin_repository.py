from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import Admin, AdminSession


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_email(self, email: str) -> Admin | None:
        return await self._session.scalar(select(Admin).where(Admin.email == email))

    async def add(self, admin: Admin) -> None:
        self._session.add(admin)
        await self._session.commit()


class AdminSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_token_hash(self, token_hash: str) -> AdminSession | None:
        return await self._session.scalar(
            select(AdminSession)
            .where(AdminSession.token_hash == token_hash)
            .options(joinedload(AdminSession.admin))
        )

    async def add(self, admin_session: AdminSession) -> None:
        self._session.add(admin_session)
        await self._session.commit()

    async def save(self) -> None:
        await self._session.commit()

    async def delete(self, admin_session: AdminSession) -> None:
        await self._session.delete(admin_session)
        await self._session.commit()

    async def delete_expired(self, admin_id: int, now: datetime) -> None:
        await self._session.execute(
            delete(AdminSession).where(
                AdminSession.admin_id == admin_id, AdminSession.expires_at <= now
            )
        )
