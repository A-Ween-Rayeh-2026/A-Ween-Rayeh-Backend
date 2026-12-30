from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query

from app.routers.dependencies import CityServiceDep, SlugPath
from app.routers.security import ADMIN_ONLY, ADMIN_RESPONSES
from app.schemas.city import CityChange, CityCreate, CityResponse
from app.schemas.error import ErrorResponse
from app.schemas.page import PageQuery, PageResponse

router = APIRouter(prefix="/cities", tags=["cities"])

NOT_FOUND = {404: {"model": ErrorResponse}}
CONFLICT = {409: {"model": ErrorResponse}}


@router.get("")
async def list_cities(
    query: Annotated[PageQuery, Query()], cities: CityServiceDep
) -> PageResponse[CityResponse]:
    page = await cities.find_page(query)
    return PageResponse(
        items=[CityResponse.model_validate(city) for city in page.items],
        total=page.total,
        limit=query.limit,
        offset=query.offset,
    )


@router.get("/{slug}", responses=NOT_FOUND)
async def get_city(slug: SlugPath, cities: CityServiceDep) -> CityResponse:
    return CityResponse.model_validate(await cities.get(slug))


@router.post(
    "",
    status_code=HTTPStatus.CREATED,
    dependencies=ADMIN_ONLY,
    responses={**ADMIN_RESPONSES, **CONFLICT},
)
async def create_city(data: CityCreate, cities: CityServiceDep) -> CityResponse:
    """Admin only."""
    return CityResponse.model_validate(await cities.create(data))


@router.patch("/{slug}", dependencies=ADMIN_ONLY, responses={**ADMIN_RESPONSES, **NOT_FOUND})
async def change_city(slug: SlugPath, change: CityChange, cities: CityServiceDep) -> CityResponse:
    """Admin only. Changes the fields sent and keeps the others."""
    return CityResponse.model_validate(await cities.change(slug, change))


@router.delete(
    "/{slug}",
    status_code=HTTPStatus.NO_CONTENT,
    dependencies=ADMIN_ONLY,
    responses={**ADMIN_RESPONSES, **NOT_FOUND, **CONFLICT},
)
async def delete_city(slug: SlugPath, cities: CityServiceDep) -> None:
    """Admin only. Refused with 409 while checkpoints or roads still use the city."""
    await cities.delete(slug)
