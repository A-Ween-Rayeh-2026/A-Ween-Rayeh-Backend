from http import HTTPStatus

from fastapi import APIRouter, Depends, Request, Response

from app.core.config import settings
from app.core.constants import SESSION_COOKIE, SESSION_LIFETIME
from app.routers.security import AuthServiceDep, CurrentSession, require_trusted_origin
from app.schemas.error import ErrorResponse
from app.schemas.session import SessionResponse, SignInRequest, UserSummary
from app.services.auth_service import SignedIn

router = APIRouter(
    prefix="/sessions",
    tags=["sign-in"],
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
    """Sign a user in. The signed token (a JWT) is kept in an httpOnly cookie."""
    client_ip = request.client.host if request.client else "unknown"
    new_sign_in = await auth.sign_in(credentials.email, credentials.password, client_ip)
    response.set_cookie(
        SESSION_COOKIE,
        new_sign_in.token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return _present(new_sign_in.signed_in)


@router.get("/current", responses=UNAUTHORIZED)
async def get_current_session(current: CurrentSession) -> SessionResponse:
    """Return the signed-in user, or 401."""
    return _present(current)


@router.delete("/current", status_code=HTTPStatus.NO_CONTENT)
def sign_out(response: Response) -> None:
    """Sign out by deleting the cookie. Succeeds even when signed out, so it is safe to repeat."""
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=settings.session_cookie_secure, samesite="lax"
    )


def _present(signed_in: SignedIn) -> SessionResponse:
    user = signed_in.user
    return SessionResponse(
        user=UserSummary(email=user.email, role=user.role), expires_at=signed_in.expires_at
    )
