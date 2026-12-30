from app.core.errors import ConflictError, NotFoundError
from app.models import City
from app.repositories.city_repository import CityRepository
from app.repositories.page import Page
from app.schemas.city import CityChange, CityCreate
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

    async def create(self, data: CityCreate) -> City:
        if await self._cities.get_by_slug(data.slug) is not None:
            raise ConflictError(f"The slug '{data.slug}' is already used by a city")
        city = City(**data.model_dump())
        await self._cities.add(city)
        return city

    async def change(self, slug: str, change: CityChange) -> City:
        city = await self.get(slug)
        for field, value in change.changes().items():
            setattr(city, field, value)
        await self._cities.save()
        return city

    async def delete(self, slug: str) -> None:
        city = await self.get(slug)
        # Refused rather than cascaded: deleting a city must never delete checkpoints with it.
        if await self._cities.is_used(city):
            raise ConflictError(
                f"The city '{slug}' still has checkpoints or roads. Move or delete them first"
            )
        await self._cities.delete(city)
