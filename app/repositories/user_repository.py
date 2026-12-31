from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: int) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        return await self._session.scalar(select(User).where(User.email == email))

    async def end_sign_ins(self, user: User) -> None:
        """Raise the user's token version, so every token issued so far stops working.

        Done in the database, so two sign-outs at the same moment both count.
        """
        await self._session.execute(
            update(User).where(User.id == user.id).values(token_version=User.token_version + 1)
        )
        await self._session.commit()

    async def add(self, user: User) -> None:
        self._session.add(user)
        await self._session.commit()
