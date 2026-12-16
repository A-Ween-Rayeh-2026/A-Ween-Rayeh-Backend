from fastapi import FastAPI

from app.core.error_handlers import register_error_handlers
from app.routers import health
from app.schemas.error import ErrorResponse

API_PREFIX = "/api/v1"

app = FastAPI(
    title="A Ween Rayeh API",
    version="0.1.0",
    # Replaces FastAPI's default 422 shape in the generated documentation.
    responses={status: {"model": ErrorResponse} for status in (422, 500, 503)},
)
register_error_handlers(app)
app.include_router(health.router, prefix=API_PREFIX)
