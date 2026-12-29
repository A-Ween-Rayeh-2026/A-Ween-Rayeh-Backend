"""Turns every exception into the same JSON shape, `ErrorResponse`."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.errors import AppError
from app.schemas.error import ErrorDetail, ErrorResponse, FieldError


class ErrorHandlers:
    """Registers one handler per kind of error, each answering with an `ErrorResponse`."""

    def register(self, app: FastAPI) -> None:
        app.add_exception_handler(AppError, self._handle_app_error)
        app.add_exception_handler(HTTPException, self._handle_http_exception)
        app.add_exception_handler(RequestValidationError, self._handle_validation_error)
        app.add_exception_handler(Exception, self._handle_unexpected_error)

    async def _handle_app_error(self, request: Request, error: AppError) -> JSONResponse:
        detail = ErrorDetail(code=error.code, message=error.message)
        return self._build_response(error.status, detail, error.headers)

    async def _handle_http_exception(self, request: Request, error: HTTPException) -> JSONResponse:
        """Cover errors raised by the framework, such as an unknown URL or a wrong method."""
        code = HTTPStatus(error.status_code).name.lower()
        detail = ErrorDetail(code=code, message=str(error.detail))
        return self._build_response(error.status_code, detail, error.headers)

    async def _handle_validation_error(
        self, request: Request, error: RequestValidationError
    ) -> JSONResponse:
        fields = [
            FieldError(field=self._name_field(item), code=item["type"], message=item["msg"])
            for item in error.errors()
        ]
        detail = ErrorDetail(
            code="validation_error", message="The request is invalid", fields=fields
        )
        return self._build_response(HTTPStatus.UNPROCESSABLE_ENTITY, detail)

    async def _handle_unexpected_error(self, request: Request, error: Exception) -> JSONResponse:
        """Hide the cause from the client. The server still logs the full traceback."""
        detail = ErrorDetail(code="internal_error", message="Something went wrong on the server")
        return self._build_response(HTTPStatus.INTERNAL_SERVER_ERROR, detail)

    def _name_field(self, item: Mapping[str, Any]) -> str:
        """Turn a location such as ("body", "cities", 0) into "cities.0"."""
        source, *path = item["loc"]
        # For malformed JSON the path is a character position, not a field.
        if not path or item["type"] == "json_invalid":
            return str(source)
        return ".".join(str(part) for part in path)

    def _build_response(
        self, status: int, detail: ErrorDetail, headers: Mapping[str, str] | None = None
    ) -> JSONResponse:
        body = ErrorResponse(error=detail).model_dump()
        return JSONResponse(body, status_code=status, headers=headers)
