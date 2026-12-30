from collections.abc import Collection

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import City, Location
from app.models.location import location_cities
from app.repositories.page import Page


class CityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_page(self, *, search: str | None, limit: int, offset: int) -> Page[City]:
        query = select(City)
        if search:
            query = query.where(
                or_(
                    City.name_ar.icontains(search, autoescape=True),
                    City.name_en.icontains(search, autoescape=True),
                )
            )
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        cities = await self._session.scalars(
            query.order_by(City.name_en, City.id).limit(limit).offset(offset)
        )
        return Page(items=list(cities), total=total or 0)

    async def get_by_slug(self, slug: str) -> City | None:
        return await self._session.scalar(select(City).where(City.slug == slug))

    async def find_by_slugs(self, slugs: Collection[str]) -> list[City]:
        return list(await self._session.scalars(select(City).where(City.slug.in_(slugs))))

    async def is_used(self, city: City) -> bool:
        """Whether any checkpoint or road belongs to this city or ends in it."""
        in_a_location = exists().where(location_cities.c.city_id == city.id)
        ends_a_road = exists().where(
            or_(Location.start_city_id == city.id, Location.end_city_id == city.id)
        )
        return bool(await self._session.scalar(select(or_(in_a_location, ends_a_road))))

    async def add(self, city: City) -> None:
        self._session.add(city)
        await self._session.commit()

    async def save(self) -> None:
        await self._session.commit()

    async def delete(self, city: City) -> None:
        await self._session.delete(city)
        await self._session.commit()
