from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.error_handlers import register_error_handlers
from app.routers import checkpoints, cities, health, roads, sessions
from app.schemas.error import ErrorResponse

API_PREFIX = "/api/v1"

app = FastAPI(
    title="A Ween Rayeh API",
    version="0.1.0",
    # Replaces FastAPI's default 422 shape in the generated documentation.
    responses={status: {"model": ErrorResponse} for status in (422, 500, 503)},
)
register_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
for module in (health, cities, checkpoints, roads, sessions):
    app.include_router(module.router, prefix=API_PREFIX)
