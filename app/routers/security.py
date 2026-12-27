"""Checks shared by every endpoint that needs a signed-in user or an admin."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie

from app.core.config import settings
from app.core.database import SessionDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import FailureLimiter
from app.core.security import PasswordHasher, SessionTokens
from app.models import UserRole, UserSession
from app.repositories.user_repository import UserRepository, UserSessionRepository
from app.services.auth_service import AuthService, SignInLimits

SESSION_COOKIE = "session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

FIFTEEN_MINUTES = 15 * 60
# The address limit is looser: behind the frontend's proxy, all users share one address.
sign_in_limits = SignInLimits(
    per_email=FailureLimiter(max_failures=5, window_seconds=FIFTEEN_MINUTES),
    per_ip=FailureLimiter(max_failures=30, window_seconds=FIFTEEN_MINUTES),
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

    Clients that are not browsers, such as Postman, send no Origin and are allowed.
    """
    origin = request.headers.get("origin")
    if request.method in SAFE_METHODS or origin is None:
        return
    if origin not in settings.cors_origins:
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
