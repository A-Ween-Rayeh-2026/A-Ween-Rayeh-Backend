import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path

TEST_DATABASE = "ween_rayeh_test"
# Set before importing the app, so nothing in a test run can reach the development database.
os.environ["POSTGRES_DB"] = TEST_DATABASE

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import settings
from app.core.database import get_session
from app.main import app
from tests.factories import ADMIN_PASSWORD, build_admin

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"


async def recreate_test_database() -> None:
    connection = await asyncpg.connect(
        user=settings.postgres_user,
        password=settings.postgres_password,
        host=settings.postgres_host,
        port=settings.postgres_port,
        database="postgres",
    )
    try:
        await connection.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
        await connection.execute(f"CREATE DATABASE {TEST_DATABASE}")
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(ALEMBIC_INI)


@pytest.fixture(scope="session")
def migrated_database(alembic_config: Config) -> None:
    """Build the test database with the real migrations, so they are tested too."""
    asyncio.run(recreate_test_database())
    command.upgrade(alembic_config, "head")


@pytest.fixture
async def session(migrated_database: None) -> AsyncIterator[AsyncSession]:
    """Provide a session whose changes, even committed ones, are undone after the test."""
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as test_session:
            yield test_session
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """Provide an HTTP client that shares the test's database session."""
    app.dependency_overrides[get_session] = lambda: session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test/api/v1"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()


@pytest.fixture
async def admin_client(client: AsyncClient, session: AsyncSession) -> AsyncClient:
    """The same client, signed in as an admin. Its cookie is sent with every later request."""
    session.add(build_admin())
    await session.commit()
    response = await client.post(
        "/sessions", json={"email": "admin@example.com", "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 201
    return client
