from app.core.errors import NotFoundError
from app.models import City
from app.repositories.city_repository import CityRepository
from app.repositories.page import Page
from app.schemas.page import PageQuery


class CityService:
    def __init__(self, cities: CityRepository) -> None:
        self._cities = cities

    async def find_page(self, query: PageQuery) -> Page[City]:
        return await self._cities.find_page(
            search=query.search, limit=query.limit, offset=query.offset
        )

    async def get(self, slug: str) -> City:
        city = await self._cities.get_by_slug(slug)
        if city is None:
            raise NotFoundError(f"No city with slug '{slug}'")
        return city
