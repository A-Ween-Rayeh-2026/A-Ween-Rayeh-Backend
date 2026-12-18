from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import City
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
