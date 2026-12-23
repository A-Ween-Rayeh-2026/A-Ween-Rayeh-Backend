from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query

from app.models import LocationType
from app.routers.dependencies import LocationServiceDep, SlugPath
from app.routers.location_presenter import present_road
from app.routers.security import ADMIN_ONLY, ADMIN_RESPONSES, IncludeInactive
from app.schemas.error import ErrorResponse
from app.schemas.location import LocationQuery, RoadChange, RoadCreate, RoadResponse
from app.schemas.page import PageResponse

router = APIRouter(prefix="/roads", tags=["roads"])

ROAD = LocationType.ROAD
NOT_FOUND = {404: {"model": ErrorResponse}}


@router.get("", responses=ADMIN_RESPONSES)
async def list_roads(
    query: Annotated[LocationQuery, Query()],
    include_inactive: IncludeInactive,
    locations: LocationServiceDep,
) -> PageResponse[RoadResponse]:
    page = await locations.find_page(ROAD, query, include_inactive=include_inactive)
    return PageResponse(
        items=[present_road(match.location, match.distance_meters) for match in page.items],
        total=page.total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/{slug}", responses={**ADMIN_RESPONSES, **NOT_FOUND})
async def get_road(
    slug: SlugPath, include_inactive: IncludeInactive, locations: LocationServiceDep
) -> RoadResponse:
    return present_road(await locations.get(ROAD, slug, include_inactive=include_inactive))


@router.post(
    "",
    status_code=HTTPStatus.CREATED,
    dependencies=ADMIN_ONLY,
    responses={**ADMIN_RESPONSES, 409: {"model": ErrorResponse}},
)
async def create_road(data: RoadCreate, locations: LocationServiceDep) -> RoadResponse:
    """Admin only."""
    return present_road(await locations.create_road(data))


@router.patch("/{slug}", dependencies=ADMIN_ONLY, responses={**ADMIN_RESPONSES, **NOT_FOUND})
async def change_road(
    slug: SlugPath, change: RoadChange, locations: LocationServiceDep
) -> RoadResponse:
    """Admin only. Changes the fields sent and keeps the others.

    The road's cities are always its two ends.
    """
    return present_road(await locations.change_road(slug, change))


@router.delete(
    "/{slug}",
    status_code=HTTPStatus.NO_CONTENT,
    dependencies=ADMIN_ONLY,
    responses={**ADMIN_RESPONSES, **NOT_FOUND},
)
async def delete_road(slug: SlugPath, locations: LocationServiceDep) -> None:
    """Admin only. To hide a road but keep it, set `is_active` to false instead."""
    await locations.delete(ROAD, slug)
