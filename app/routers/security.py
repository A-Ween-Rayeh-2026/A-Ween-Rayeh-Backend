"""Checks shared by every endpoint that needs a signed-in admin."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie

from app.core.config import settings
from app.core.database import SessionDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import FailureLimiter
from app.core.security import PasswordHasher, SessionTokens
from app.models import AdminSession
from app.repositories.admin_repository import AdminRepository, AdminSessionRepository
from app.services.auth_service import AuthService, SignInLimits

SESSION_COOKIE = "admin_session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

FIFTEEN_MINUTES = 15 * 60
# The address limit is looser: behind the frontend's proxy, all admins share one address.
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
        AdminRepository(session),
        AdminSessionRepository(session),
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


async def get_current_session(token: SessionToken, auth: AuthServiceDep) -> AdminSession:
    if not token:
        raise UnauthorizedError("Sign in to continue")
    return await auth.authenticate(token)


CurrentSession = Annotated[AdminSession, Depends(get_current_session)]
