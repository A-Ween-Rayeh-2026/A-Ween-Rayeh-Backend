from http import HTTPStatus

from fastapi import APIRouter, Depends, Request, Response

from app.core.config import settings
from app.models import AdminSession
from app.routers.security import (
    SESSION_COOKIE,
    AuthServiceDep,
    CurrentSession,
    SessionToken,
    require_trusted_origin,
)
from app.schemas.error import ErrorResponse
from app.schemas.session import AdminSummary, SessionResponse, SignInRequest
from app.services.auth_service import SESSION_LIFETIME

router = APIRouter(
    prefix="/sessions",
    tags=["admin sign-in"],
    dependencies=[Depends(require_trusted_origin)],
    responses={403: {"model": ErrorResponse}},
)

UNAUTHORIZED = {401: {"model": ErrorResponse}}


@router.post(
    "",
    status_code=HTTPStatus.CREATED,
    responses={**UNAUTHORIZED, 429: {"model": ErrorResponse}},
)
async def sign_in(
    credentials: SignInRequest, request: Request, response: Response, auth: AuthServiceDep
) -> SessionResponse:
    """Sign an admin in. The session is kept in an httpOnly cookie."""
    client_ip = request.client.host if request.client else "unknown"
    new_session = await auth.sign_in(credentials.email, credentials.password, client_ip)
    response.set_cookie(
        SESSION_COOKIE,
        new_session.token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return _present(new_session.session)


@router.get("/current", responses=UNAUTHORIZED)
async def get_current_session(current: CurrentSession) -> SessionResponse:
    """Return the signed-in admin, or 401."""
    return _present(current)


@router.delete("/current", status_code=HTTPStatus.NO_CONTENT)
async def sign_out(token: SessionToken, response: Response, auth: AuthServiceDep) -> None:
    """Sign out. Succeeds even without a session, so it is safe to repeat."""
    if token:
        await auth.sign_out(token)
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=settings.session_cookie_secure, samesite="lax"
    )


def _present(admin_session: AdminSession) -> SessionResponse:
    return SessionResponse(
        admin=AdminSummary(email=admin_session.admin.email), expires_at=admin_session.expires_at
    )
