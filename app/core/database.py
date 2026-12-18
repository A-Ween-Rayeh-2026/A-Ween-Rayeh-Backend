import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)

engine = create_async_engine(settings.database_url, pool_pre_ping=True)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Provide one connected database session per request."""
    async with session_factory() as session:
        # Connecting here, not on the first query, gives every endpoint the same 503 error.
        try:
            await session.connection()
        # asyncpg raises OSError, not SQLAlchemyError, when the server is unreachable.
        except (SQLAlchemyError, OSError) as error:
            logger.exception("Could not connect to the database")
            raise ServiceUnavailableError("The database is unavailable") from error
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
