"""Checks shared by every endpoint that needs a signed-in user or an admin."""

from typing import Annotated, Any

from fastapi import Depends, Query, Request
from fastapi.security import APIKeyCookie

from app.core.config import settings
from app.core.constants import (
    MAX_FAILURES_PER_EMAIL,
    MAX_FAILURES_PER_IP,
    SAFE_METHODS,
    SESSION_COOKIE,
    SIGN_IN_WINDOW_SECONDS,
)
from app.core.database import SessionDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import FailureLimiter
from app.core.security import PasswordHasher, SessionTokens
from app.models import UserRole, UserSession
from app.repositories.user_repository import UserRepository, UserSessionRepository
from app.schemas.error import ErrorResponse
from app.services.auth_service import AuthService, SignInLimits

sign_in_limits = SignInLimits(
    per_email=FailureLimiter(MAX_FAILURES_PER_EMAIL, window_seconds=SIGN_IN_WINDOW_SECONDS),
    per_ip=FailureLimiter(MAX_FAILURES_PER_IP, window_seconds=SIGN_IN_WINDOW_SECONDS),
)

# One of each for the whole app: building the hasher computes a slow Argon2 hash.
password_hasher = PasswordHasher()
session_tokens = SessionTokens()

session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)
SessionToken = Annotated[str | None, Depends(session_cookie)]


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(
        UserRepository(session),
        UserSessionRepository(session),
        sign_in_limits,
        password_hasher,
        session_tokens,
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def require_trusted_origin(request: Request) -> None:
    """Reject changes requested by pages on other websites, which browsers mark with Origin.

    Allowed: the frontend, the API's own pages such as /docs, and clients that are not browsers,
    such as Postman, which send no Origin.
    """
    origin = request.headers.get("origin")
    if request.method in SAFE_METHODS or origin is None:
        return
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin != own_origin and origin not in settings.cors_origins:
        raise ForbiddenError(f"Requests from '{origin}' are not allowed")


async def get_current_session(token: SessionToken, auth: AuthServiceDep) -> UserSession:
    if not token:
        raise UnauthorizedError("Sign in to continue")
    return await auth.authenticate(token)


CurrentSession = Annotated[UserSession, Depends(get_current_session)]


def require_admin(current: CurrentSession) -> UserSession:
    """401 without a session, 403 for a signed-in user who is not an admin."""
    if current.user.role != UserRole.ADMIN:
        raise ForbiddenError("This needs an admin account")
    return current


CurrentAdmin = Annotated[UserSession, Depends(require_admin)]


# For endpoints that change data. The origin check runs first, so a foreign site gets 403.
ADMIN_ONLY = [Depends(require_trusted_origin), Depends(require_admin)]
ADMIN_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
}


async def allow_inactive(
    token: SessionToken,
    auth: AuthServiceDep,
    include_inactive: Annotated[
        bool, Query(description="Also return inactive items. Needs a signed-in admin")
    ] = False,
) -> bool:
    """Inactive items are hidden from the public, so asking for them needs a signed-in admin."""
    if include_inactive:
        require_admin(await get_current_session(token, auth))
    return include_inactive


IncludeInactive = Annotated[bool, Depends(allow_inactive)]
