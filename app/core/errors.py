from collections.abc import Mapping
from http import HTTPStatus


class AppError(Exception):
    """Parent of every expected error. Services raise these without knowing about HTTP responses."""

    status = HTTPStatus.INTERNAL_SERVER_ERROR
    code = "internal_error"

    def __init__(self, message: str, headers: Mapping[str, str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.headers = headers


class InvalidInputError(AppError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_input"


class NotFoundError(AppError):
    status = HTTPStatus.NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    status = HTTPStatus.CONFLICT
    code = "conflict"


class UnauthorizedError(AppError):
    """No valid session: the client must sign in."""

    status = HTTPStatus.UNAUTHORIZED
    code = "unauthorized"


class InvalidCredentialsError(UnauthorizedError):
    code = "invalid_credentials"


class ForbiddenError(AppError):
    status = HTTPStatus.FORBIDDEN
    code = "forbidden"


class AccountDisabledError(ForbiddenError):
    code = "account_disabled"


class TooManyAttemptsError(AppError):
    status = HTTPStatus.TOO_MANY_REQUESTS
    code = "too_many_attempts"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            "Too many failed attempts. Try again later",
            headers={"Retry-After": str(retry_after_seconds)},
        )


class ServiceUnavailableError(AppError):
    status = HTTPStatus.SERVICE_UNAVAILABLE
    code = "service_unavailable"
