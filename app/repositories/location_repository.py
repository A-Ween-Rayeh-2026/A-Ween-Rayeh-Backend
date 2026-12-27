from dataclasses import dataclass

from sqlalchemy import ColumnElement, exists, func, null, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import City, Location, LocationType
from app.repositories.page import Page

EARTH_RADIUS_METERS = 6_371_000
LOAD_RELATED_CITIES = (
    selectinload(Location.cities),
    selectinload(Location.start_city),
    selectinload(Location.end_city),
)


@dataclass(frozen=True)
class SearchArea:
    latitude: float
    longitude: float
    radius_meters: int


@dataclass(frozen=True)
class LocationFilter:
    """Conditions a location must meet. Empty ones are ignored."""

    type: LocationType
    city_slugs: tuple[str, ...] = ()
    slugs: tuple[str, ...] = ()
    search: str | None = None
    area: SearchArea | None = None
    include_inactive: bool = False


@dataclass(frozen=True)
class LocationMatch:
    """A found location, with its distance when the search had an area."""

    location: Location
    distance_meters: float | None


class LocationRepository:
    """Stores checkpoints and roads. Reads skip inactive ones unless asked to include them."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_page(
        self, location_filter: LocationFilter, *, limit: int, offset: int
    ) -> Page[LocationMatch]:
        area = location_filter.area
        distance = self._distance_from(area) if area else null()
        conditions = self._build_conditions(location_filter)
        if area:
            conditions.append(distance <= area.radius_meters)

        total = await self._session.scalar(
            select(func.count()).select_from(Location).where(*conditions)
        )
        rows = await self._session.execute(
            select(Location, distance)
            .where(*conditions)
            .options(*LOAD_RELATED_CITIES)
            .order_by(distance if area else Location.name_en, Location.id)
            .limit(limit)
            .offset(offset)
        )
        matches = [LocationMatch(location, meters) for location, meters in rows]
        return Page(items=matches, total=total or 0)

    async def get_by_slug(
        self, location_type: LocationType, slug: str, *, include_inactive: bool = False
    ) -> Location | None:
        query = select(Location).where(Location.type == location_type, Location.slug == slug)
        if not include_inactive:
            query = query.where(Location.is_active)
        return await self._session.scalar(query.options(*LOAD_RELATED_CITIES))

    async def slug_exists(self, slug: str) -> bool:
        """Checkpoints and roads share one set of slugs."""
        return bool(await self._session.scalar(select(exists().where(Location.slug == slug))))

    async def add(self, location: Location) -> None:
        self._session.add(location)
        await self._session.commit()

    async def save(self) -> None:
        await self._session.commit()

    async def delete(self, location: Location) -> None:
        await self._session.delete(location)
        await self._session.commit()

    @staticmethod
    def _build_conditions(location_filter: LocationFilter) -> list[ColumnElement[bool]]:
        conditions = [Location.type == location_filter.type]
        if not location_filter.include_inactive:
            conditions.append(Location.is_active)
        if location_filter.city_slugs:
            # EXISTS, not a join: a location in two requested cities must appear once.
            conditions.append(Location.cities.any(City.slug.in_(location_filter.city_slugs)))
        if location_filter.slugs:
            conditions.append(Location.slug.in_(location_filter.slugs))
        if location_filter.search:
            conditions.append(
                or_(
                    Location.name_ar.icontains(location_filter.search, autoescape=True),
                    Location.name_en.icontains(location_filter.search, autoescape=True),
                )
            )
        return conditions

    @staticmethod
    def _distance_from(area: SearchArea) -> ColumnElement[float]:
        """Build the haversine formula: the distance in meters over the Earth's surface."""
        half_latitude_change = func.radians(Location.latitude - area.latitude) / 2
        half_longitude_change = func.radians(Location.longitude - area.longitude) / 2
        haversine = func.power(func.sin(half_latitude_change), 2) + (
            func.cos(func.radians(area.latitude))
            * func.cos(func.radians(Location.latitude))
            * func.power(func.sin(half_longitude_change), 2)
        )
        # Rounding can push the value just above 1, which asin rejects.
        return 2 * EARTH_RADIUS_METERS * func.asin(func.sqrt(func.least(1.0, haversine)))
