"""Checks shared by every endpoint that needs a signed-in admin."""

from typing import Annotated, Any

from fastapi import Depends, Query, Request
from fastapi.security import APIKeyCookie

from app.core.config import settings
from app.core.database import SessionDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import FailureLimiter
from app.models import AdminSession
from app.repositories.admin_repository import AdminRepository, AdminSessionRepository
from app.schemas.error import ErrorResponse
from app.services.auth_service import AuthService, SignInLimits

SESSION_COOKIE = "admin_session"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

FIFTEEN_MINUTES = 15 * 60
# The address limit is looser: behind the frontend's proxy, all admins share one address.
sign_in_limits = SignInLimits(
    per_email=FailureLimiter(max_failures=5, window_seconds=FIFTEEN_MINUTES),
    per_ip=FailureLimiter(max_failures=30, window_seconds=FIFTEEN_MINUTES),
)

session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)
SessionToken = Annotated[str | None, Depends(session_cookie)]


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(AdminRepository(session), AdminSessionRepository(session), sign_in_limits)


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


async def get_current_session(token: SessionToken, auth: AuthServiceDep) -> AdminSession:
    if not token:
        raise UnauthorizedError("Sign in to continue")
    return await auth.authenticate(token)


CurrentSession = Annotated[AdminSession, Depends(get_current_session)]


# For endpoints that change data. The origin check runs first, so a foreign site gets 403.
ADMIN_ONLY = [Depends(require_trusted_origin), Depends(get_current_session)]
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
        await get_current_session(token, auth)
    return include_inactive


IncludeInactive = Annotated[bool, Depends(allow_inactive)]
