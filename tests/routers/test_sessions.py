from collections.abc import Iterator
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Admin, AdminSession
from app.routers.security import SESSION_COOKIE, sign_in_limits
from tests.factories import ADMIN_PASSWORD, build_admin

CURRENT = "/sessions/current"


@pytest.fixture(autouse=True)
def clear_sign_in_limits() -> Iterator[None]:
    yield
    for limiter in (sign_in_limits.per_email, sign_in_limits.per_ip):
        limiter.clear()


@pytest.fixture
async def admin(session: AsyncSession) -> Admin:
    admin = build_admin()
    session.add_all([admin, build_admin("disabled@example.com", is_active=False)])
    await session.commit()
    return admin


async def sign_in(
    client: AsyncClient, email: str = "admin@example.com", password: str = ADMIN_PASSWORD
):
    return await client.post("/sessions", json={"email": email, "password": password})


async def test_sign_in_sets_a_protected_cookie(client: AsyncClient, admin: Admin) -> None:
    response = await sign_in(client, email="  Admin@Example.com ")

    assert response.status_code == 201
    assert response.json()["admin"] == {"email": "admin@example.com"}
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=28800" in cookie


async def test_cookie_opens_the_current_session(client: AsyncClient, admin: Admin) -> None:
    await sign_in(client)

    response = await client.get(CURRENT)

    assert response.status_code == 200
    assert response.json()["admin"]["email"] == "admin@example.com"


async def test_only_a_hash_of_the_token_is_stored(
    client: AsyncClient, admin: Admin, session: AsyncSession
) -> None:
    token = (await sign_in(client)).cookies[SESSION_COOKIE]

    stored = await session.scalar(select(AdminSession.token_hash))

    assert stored is not None
    assert token not in stored
    assert len(stored) == 64


@pytest.mark.parametrize(
    ("email", "password"),
    [("admin@example.com", "wrong password"), ("nobody@example.com", ADMIN_PASSWORD)],
    ids=["wrong password", "unknown email"],
)
async def test_wrong_email_and_wrong_password_get_the_same_error(
    client: AsyncClient, admin: Admin, email: str, password: str
) -> None:
    response = await sign_in(client, email, password)

    assert response.status_code == 401
    assert response.json()["error"] == {
        "code": "invalid_credentials",
        "message": "The email or password is incorrect",
        "fields": [],
    }
    assert "set-cookie" not in response.headers


async def test_disabled_account_is_named_only_with_the_right_password(
    client: AsyncClient, admin: Admin
) -> None:
    wrong = await sign_in(client, "disabled@example.com", "wrong password")
    right = await sign_in(client, "disabled@example.com")

    assert wrong.json()["error"]["code"] == "invalid_credentials"
    assert right.status_code == 403
    assert right.json()["error"]["code"] == "account_disabled"
    assert "set-cookie" not in right.headers


async def test_too_many_wrong_passwords_block_the_account(
    client: AsyncClient, admin: Admin
) -> None:
    for _ in range(5):
        await sign_in(client, password="wrong password")

    response = await sign_in(client)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "too_many_attempts"
    assert int(response.headers["retry-after"]) > 0


async def test_requests_without_a_valid_cookie_are_401(client: AsyncClient, admin: Admin) -> None:
    assert (await client.get(CURRENT)).status_code == 401

    client.cookies.set(SESSION_COOKIE, "made-up-token")
    response = await client.get(CURRENT)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


@pytest.mark.parametrize(
    "change",
    [
        {"expires_at": AdminSession.created_at},
        {"last_used_at": AdminSession.last_used_at - timedelta(hours=2)},
    ],
    ids=["past its lifetime", "idle too long"],
)
async def test_old_session_is_rejected(
    client: AsyncClient, admin: Admin, session: AsyncSession, change: dict
) -> None:
    await sign_in(client)
    await session.execute(update(AdminSession).values(**change))

    assert (await client.get(CURRENT)).status_code == 401


async def test_disabling_an_admin_ends_their_session_at_once(
    client: AsyncClient, admin: Admin, session: AsyncSession
) -> None:
    await sign_in(client)
    admin.is_active = False
    await session.commit()

    first = await client.get(CURRENT)
    second = await client.get(CURRENT)

    assert (first.status_code, first.json()["error"]["code"]) == (403, "account_disabled")
    assert second.status_code == 401


async def test_sign_out_ends_the_session_and_clears_the_cookie(
    client: AsyncClient, admin: Admin
) -> None:
    token = (await sign_in(client)).cookies[SESSION_COOKIE]

    response = await client.delete(CURRENT)

    assert response.status_code == 204
    assert f'{SESSION_COOKIE}=""' in response.headers["set-cookie"]
    client.cookies.set(SESSION_COOKIE, token)
    assert (await client.get(CURRENT)).status_code == 401
    assert (await client.delete(CURRENT)).status_code == 204


async def test_sign_in_from_another_website_is_forbidden(client: AsyncClient, admin: Admin) -> None:
    response = await client.post(
        "/sessions",
        json={"email": "admin@example.com", "password": ADMIN_PASSWORD},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_sign_in_from_the_frontend_is_allowed(client: AsyncClient, admin: Admin) -> None:
    response = await client.post(
        "/sessions",
        json={"email": "admin@example.com", "password": ADMIN_PASSWORD},
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 201


async def test_sign_in_from_the_api_documentation_page_is_allowed(
    client: AsyncClient, admin: Admin
) -> None:
    response = await client.post(
        "/sessions",
        json={"email": "admin@example.com", "password": ADMIN_PASSWORD},
        headers={"Origin": "http://test"},
    )

    assert response.status_code == 201


async def test_form_posts_are_not_accepted(client: AsyncClient, admin: Admin) -> None:
    response = await client.post(
        "/sessions", data={"email": "admin@example.com", "password": ADMIN_PASSWORD}
    )

    assert response.status_code == 422
