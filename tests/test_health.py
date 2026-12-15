from collections.abc import AsyncIterator

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import settings
from app.core.database import get_session
from app.main import app

UNUSED_PORT = 1


async def test_health_is_ok_when_database_is_reachable(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_is_503_when_database_is_unreachable(client: AsyncClient) -> None:
    unreachable_engine = create_async_engine(settings.database_url.set(port=UNUSED_PORT))

    async def get_unreachable_session() -> AsyncIterator[AsyncSession]:
        async with AsyncSession(unreachable_engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_unreachable_session
    try:
        response = await client.get("/health")
    finally:
        app.dependency_overrides.clear()
        await unreachable_engine.dispose()

    assert response.status_code == 503
