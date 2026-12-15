import logging

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionDep

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: str


@router.get("/health")
async def get_health(session: SessionDep) -> HealthStatus:
    """Report whether the API can reach its database."""
    try:
        await session.execute(text("SELECT 1"))
    # asyncpg raises OSError, not SQLAlchemyError, when the server is unreachable.
    except (SQLAlchemyError, OSError) as error:
        logger.exception("Health check could not reach the database")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Database is unavailable"
        ) from error
    return HealthStatus(status="ok")
