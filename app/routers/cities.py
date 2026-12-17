from typing import Annotated

from fastapi import APIRouter, Query

from app.routers.dependencies import CityServiceDep, SlugPath
from app.schemas.city import CityResponse
from app.schemas.error import ErrorResponse
from app.schemas.page import PageQuery, PageResponse

router = APIRouter(prefix="/cities", tags=["cities"])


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


@router.get("/{slug}", responses={404: {"model": ErrorResponse}})
async def get_city(slug: SlugPath, cities: CityServiceDep) -> CityResponse:
    return CityResponse.model_validate(await cities.get(slug))
