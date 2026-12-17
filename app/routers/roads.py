from typing import Annotated

from fastapi import APIRouter, Query

from app.models import LocationType
from app.routers.dependencies import LocationServiceDep, SlugPath
from app.routers.location_presenter import present_road
from app.schemas.error import ErrorResponse
from app.schemas.location import LocationQuery, RoadResponse
from app.schemas.page import PageResponse

router = APIRouter(prefix="/roads", tags=["roads"])


@router.get("")
async def list_roads(
    query: Annotated[LocationQuery, Query()], locations: LocationServiceDep
) -> PageResponse[RoadResponse]:
    page = await locations.find_page(LocationType.ROAD, query)
    return PageResponse(
        items=[present_road(match.location, match.distance_meters) for match in page.items],
        total=page.total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/{slug}", responses={404: {"model": ErrorResponse}})
async def get_road(slug: SlugPath, locations: LocationServiceDep) -> RoadResponse:
    return present_road(await locations.get(LocationType.ROAD, slug))
