import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core import database
from app.core.config import settings
from app.core.database import get_session
from app.main import app

UNUSED_PORT = 1


async def test_health_is_ok_when_database_is_reachable(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_is_503_when_database_is_unreachable(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    unreachable_engine = create_async_engine(settings.database_url.set(port=UNUSED_PORT))
    monkeypatch.setattr(database, "session_factory", async_sessionmaker(unreachable_engine))
    del app.dependency_overrides[get_session]

    response = await client.get("/health")
    await unreachable_engine.dispose()

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "service_unavailable",
            "message": "The database is unavailable",
            "fields": [],
        }
    }
