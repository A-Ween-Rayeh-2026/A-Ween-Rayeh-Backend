import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, InvalidInputError
from app.core.security import verify_password
from app.routers.security import get_auth_service


async def test_new_admin_is_stored_with_a_hashed_password(session: AsyncSession) -> None:
    admin = await get_auth_service(session).create_admin(" New@Example.com", "a long password!")

    assert admin.email == "new@example.com"
    assert "a long password!" not in admin.password_hash
    assert verify_password(admin.password_hash, "a long password!")


async def test_short_password_is_refused(session: AsyncSession) -> None:
    with pytest.raises(InvalidInputError, match="12 characters"):
        await get_auth_service(session).create_admin("new@example.com", "too short")


async def test_email_can_only_be_used_once(session: AsyncSession) -> None:
    auth = get_auth_service(session)
    await auth.create_admin("new@example.com", "a long password!")

    with pytest.raises(ConflictError):
        await auth.create_admin("NEW@example.com", "another long password")
