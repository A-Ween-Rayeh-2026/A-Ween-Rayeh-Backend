from typing import Annotated

from fastapi import APIRouter, Query

from app.models import LocationType
from app.routers.dependencies import LocationServiceDep, SlugPath
from app.routers.location_presenter import present_checkpoint
from app.schemas.error import ErrorResponse
from app.schemas.location import CheckpointResponse, LocationQuery
from app.schemas.page import PageResponse

router = APIRouter(prefix="/checkpoints", tags=["checkpoints"])


@router.get("")
async def list_checkpoints(
    query: Annotated[LocationQuery, Query()], locations: LocationServiceDep
) -> PageResponse[CheckpointResponse]:
    page = await locations.find_page(LocationType.CHECKPOINT, query)
    return PageResponse(
        items=[present_checkpoint(match.location, match.distance_meters) for match in page.items],
        total=page.total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/{slug}", responses={404: {"model": ErrorResponse}})
async def get_checkpoint(slug: SlugPath, locations: LocationServiceDep) -> CheckpointResponse:
    return present_checkpoint(await locations.get(LocationType.CHECKPOINT, slug))
