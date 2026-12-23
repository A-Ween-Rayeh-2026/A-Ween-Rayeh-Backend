from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query

from app.models import LocationType
from app.routers.dependencies import LocationServiceDep, SlugPath
from app.routers.location_presenter import present_checkpoint
from app.routers.security import ADMIN_ONLY, ADMIN_RESPONSES, IncludeInactive
from app.schemas.error import ErrorResponse
from app.schemas.location import (
    CheckpointChange,
    CheckpointCreate,
    CheckpointResponse,
    LocationQuery,
)
from app.schemas.page import PageResponse

router = APIRouter(prefix="/checkpoints", tags=["checkpoints"])

CHECKPOINT = LocationType.CHECKPOINT
NOT_FOUND = {404: {"model": ErrorResponse}}


@router.get("", responses=ADMIN_RESPONSES)
async def list_checkpoints(
    query: Annotated[LocationQuery, Query()],
    include_inactive: IncludeInactive,
    locations: LocationServiceDep,
) -> PageResponse[CheckpointResponse]:
    page = await locations.find_page(CHECKPOINT, query, include_inactive=include_inactive)
    return PageResponse(
        items=[present_checkpoint(match.location, match.distance_meters) for match in page.items],
        total=page.total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/{slug}", responses={**ADMIN_RESPONSES, **NOT_FOUND})
async def get_checkpoint(
    slug: SlugPath, include_inactive: IncludeInactive, locations: LocationServiceDep
) -> CheckpointResponse:
    return present_checkpoint(
        await locations.get(CHECKPOINT, slug, include_inactive=include_inactive)
    )


@router.post(
    "",
    status_code=HTTPStatus.CREATED,
    dependencies=ADMIN_ONLY,
    responses={**ADMIN_RESPONSES, 409: {"model": ErrorResponse}},
)
async def create_checkpoint(
    data: CheckpointCreate, locations: LocationServiceDep
) -> CheckpointResponse:
    """Admin only."""
    return present_checkpoint(await locations.create_checkpoint(data))


@router.patch("/{slug}", dependencies=ADMIN_ONLY, responses={**ADMIN_RESPONSES, **NOT_FOUND})
async def change_checkpoint(
    slug: SlugPath, change: CheckpointChange, locations: LocationServiceDep
) -> CheckpointResponse:
    """Admin only. Changes the fields sent and keeps the others. `cities` replaces the list."""
    return present_checkpoint(await locations.change_checkpoint(slug, change))


@router.delete(
    "/{slug}",
    status_code=HTTPStatus.NO_CONTENT,
    dependencies=ADMIN_ONLY,
    responses={**ADMIN_RESPONSES, **NOT_FOUND},
)
async def delete_checkpoint(slug: SlugPath, locations: LocationServiceDep) -> None:
    """Admin only. To hide a checkpoint but keep it, set `is_active` to false instead."""
    await locations.delete(CHECKPOINT, slug)
