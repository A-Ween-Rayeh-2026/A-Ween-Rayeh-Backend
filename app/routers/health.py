from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import get_session

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: str


@router.get("/health", dependencies=[Depends(get_session)])
async def get_health() -> HealthStatus:
    """Report that the API is running and connected to its database."""
    return HealthStatus(status="ok")
