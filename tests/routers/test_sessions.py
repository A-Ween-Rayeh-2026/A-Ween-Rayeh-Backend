from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.constants import SESSION_COOKIE, SESSION_LIFETIME
from app.core.security import AccessTokens
from app.models import User
from app.routers.security import access_tokens, sign_in_limits
from tests.factories import PASSWORD, build_user

CURRENT = "/sessions/current"


@pytest.fixture(autouse=True)
def clear_sign_in_limits() -> Iterator[None]:
    yield
    for limiter in (sign_in_limits.per_email, sign_in_limits.per_ip):
        limiter.clear()


@pytest.fixture
async def admin(session: AsyncSession) -> User:
    admin = build_user()
    session.add_all([admin, build_user("disabled@example.com", is_active=False)])
    await session.commit()
    return admin


async def sign_in(client: AsyncClient, email: str = "admin@example.com", password: str = PASSWORD):
    return await client.post("/sessions", json={"email": email, "password": password})


async def test_sign_in_sets_a_protected_cookie(client: AsyncClient, admin: User) -> None:
    response = await sign_in(client, email="  Admin@Example.com ")

    assert response.status_code == 201
    assert response.json()["user"] == {"email": "admin@example.com", "role": "admin"}
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=28800" in cookie


async def test_cookie_opens_the_current_session(client: AsyncClient, admin: User) -> None:
    await sign_in(client)

    response = await client.get(CURRENT)

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "admin@example.com"


async def test_the_cookie_holds_a_signed_jwt_for_the_user(client: AsyncClient, admin: User) -> None:
    token = (await sign_in(client)).cookies[SESSION_COOKIE]

    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])

    assert claims["sub"] == str(admin.id)
    assert claims["role"] == "admin"
    assert claims["ver"] == 0
    assert claims["exp"] - claims["iat"] == SESSION_LIFETIME.total_seconds()


@pytest.mark.parametrize(
    ("email", "password"),
    [("admin@example.com", "wrong password"), ("nobody@example.com", PASSWORD)],
    ids=["wrong password", "unknown email"],
)
async def test_wrong_email_and_wrong_password_get_the_same_error(
    client: AsyncClient, admin: User, email: str, password: str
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
    client: AsyncClient, admin: User
) -> None:
    wrong = await sign_in(client, "disabled@example.com", "wrong password")
    right = await sign_in(client, "disabled@example.com")

    assert wrong.json()["error"]["code"] == "invalid_credentials"
    assert right.status_code == 403
    assert right.json()["error"]["code"] == "account_disabled"
    assert "set-cookie" not in right.headers


@pytest.mark.parametrize(
    "body",
    [
        {"email": 12345, "password": PASSWORD},
        {"email": "admin@example.com", "password": ["a"]},
        {"email": "admin@example.com", "password": PASSWORD, "remember": True},
    ],
    ids=["email as a number", "password as a list", "unknown field"],
)
async def test_sign_in_with_wrong_types_is_rejected(
    client: AsyncClient, admin: User, body: dict[str, object]
) -> None:
    response = await client.post("/sessions", json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_too_many_wrong_passwords_block_the_account(client: AsyncClient, admin: User) -> None:
    for _ in range(5):
        await sign_in(client, password="wrong password")

    response = await sign_in(client)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "too_many_attempts"
    assert int(response.headers["retry-after"]) > 0


async def test_requests_without_a_valid_cookie_are_401(client: AsyncClient, admin: User) -> None:
    assert (await client.get(CURRENT)).status_code == 401

    client.cookies.set(SESSION_COOKIE, "made-up-token")
    response = await client.get(CURRENT)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_an_expired_token_is_rejected(client: AsyncClient, admin: User) -> None:
    signed_long_ago = datetime.now(UTC) - SESSION_LIFETIME - timedelta(minutes=1)
    client.cookies.set(SESSION_COOKIE, access_tokens.issue(admin, signed_long_ago).token)

    assert (await client.get(CURRENT)).status_code == 401


async def test_a_token_signed_with_another_secret_is_rejected(
    client: AsyncClient, admin: User
) -> None:
    forged = AccessTokens("another secret of at least 32 bytes", SESSION_LIFETIME)
    client.cookies.set(SESSION_COOKIE, forged.issue(admin, datetime.now(UTC)).token)

    assert (await client.get(CURRENT)).status_code == 401


async def test_a_token_of_a_deleted_user_is_rejected(
    client: AsyncClient, admin: User, session: AsyncSession
) -> None:
    await sign_in(client)
    await session.delete(admin)
    await session.commit()

    assert (await client.get(CURRENT)).status_code == 401


async def test_disabling_an_admin_refuses_their_token_at_once(
    client: AsyncClient, admin: User, session: AsyncSession
) -> None:
    await sign_in(client)
    admin.is_active = False
    await session.commit()

    response = await client.get(CURRENT)

    assert (response.status_code, response.json()["error"]["code"]) == (403, "account_disabled")


async def test_sign_out_clears_the_cookie(client: AsyncClient, admin: User) -> None:
    await sign_in(client)

    response = await client.delete(CURRENT)

    assert response.status_code == 204
    assert f'{SESSION_COOKIE}=""' in response.headers["set-cookie"]
    assert (await client.get(CURRENT)).status_code == 401
    assert (await client.delete(CURRENT)).status_code == 204


async def test_a_token_kept_after_sign_out_no_longer_works(
    client: AsyncClient, admin: User
) -> None:
    token = (await sign_in(client)).cookies[SESSION_COOKIE]
    await client.delete(CURRENT)

    client.cookies.set(SESSION_COOKIE, token)

    assert (await client.get(CURRENT)).status_code == 401


async def test_sign_out_ends_the_other_sign_ins_of_the_user(
    client: AsyncClient, admin: User
) -> None:
    other_device = (await sign_in(client)).cookies[SESSION_COOKIE]
    await sign_in(client)
    await client.delete(CURRENT)

    client.cookies.set(SESSION_COOKIE, other_device)

    assert (await client.get(CURRENT)).status_code == 401


async def test_signing_in_again_after_sign_out_works(client: AsyncClient, admin: User) -> None:
    await sign_in(client)
    await client.delete(CURRENT)
    await sign_in(client)

    assert (await client.get(CURRENT)).status_code == 200


async def test_sign_in_from_another_website_is_forbidden(client: AsyncClient, admin: User) -> None:
    response = await client.post(
        "/sessions",
        json={"email": "admin@example.com", "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_sign_in_from_the_frontend_is_allowed(client: AsyncClient, admin: User) -> None:
    response = await client.post(
        "/sessions",
        json={"email": "admin@example.com", "password": PASSWORD},
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 201


async def test_sign_in_from_the_api_documentation_page_is_allowed(
    client: AsyncClient, admin: User
) -> None:
    response = await client.post(
        "/sessions",
        json={"email": "admin@example.com", "password": PASSWORD},
        headers={"Origin": "http://test"},
    )

    assert response.status_code == 201


async def test_form_posts_are_not_accepted(client: AsyncClient, admin: User) -> None:
    response = await client.post(
        "/sessions", data={"email": "admin@example.com", "password": PASSWORD}
    )

    assert response.status_code == 422
