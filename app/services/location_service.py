from app.core.errors import NotFoundError
from app.models import Location, LocationType
from app.repositories.location_repository import (
    LocationFilter,
    LocationMatch,
    LocationRepository,
    SearchArea,
)
from app.repositories.page import Page
from app.schemas.location import LocationQuery


class LocationService:
    """Finds checkpoints and roads."""

    def __init__(self, locations: LocationRepository) -> None:
        self._locations = locations

    async def find_page(
        self, location_type: LocationType, query: LocationQuery
    ) -> Page[LocationMatch]:
        location_filter = LocationFilter(
            type=location_type,
            city_slugs=tuple(query.city),
            slugs=tuple(query.slug),
            search=query.search,
            area=self._build_area(query),
        )
        return await self._locations.find_page(
            location_filter, limit=query.limit, offset=query.offset
        )

    async def get(self, location_type: LocationType, slug: str) -> Location:
        location = await self._locations.get_by_slug(location_type, slug)
        if location is None:
            raise NotFoundError(f"No {location_type} with slug '{slug}'")
        return location

    @staticmethod
    def _build_area(query: LocationQuery) -> SearchArea | None:
        if query.lat is None or query.lng is None:
            return None
        return SearchArea(latitude=query.lat, longitude=query.lng, radius_meters=query.radius_m)
