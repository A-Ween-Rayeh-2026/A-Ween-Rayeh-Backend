from pydantic import BaseModel


class FieldError(BaseModel):
    """One invalid input. `code` is stable, so the frontend can translate it."""

    field: str
    code: str
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: list[FieldError] = []


class ErrorResponse(BaseModel):
    """The body of every error response."""

    error: ErrorDetail
