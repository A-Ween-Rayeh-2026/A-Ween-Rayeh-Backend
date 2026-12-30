from collections.abc import Sequence

from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.models import City, Location, LocationType
from app.repositories.city_repository import CityRepository
from app.repositories.location_repository import (
    LocationFilter,
    LocationMatch,
    LocationRepository,
    SearchArea,
)
from app.repositories.page import Page
from app.schemas.location import (
    CheckpointChange,
    CheckpointCreate,
    LocationQuery,
    RoadChange,
    RoadCreate,
)

# Fields that are copied to the model as they are. Cities are looked up from their slugs.
PLAIN_FIELDS = {"name_ar", "name_en", "latitude", "longitude", "is_active"}


class LocationService:
    """Finds, creates, changes and deletes checkpoints and roads."""

    def __init__(self, locations: LocationRepository, cities: CityRepository) -> None:
        self._locations = locations
        self._cities = cities

    async def find_page(
        self, location_type: LocationType, query: LocationQuery, *, include_inactive: bool = False
    ) -> Page[LocationMatch]:
        location_filter = LocationFilter(
            type=location_type,
            city_slugs=tuple(query.city),
            slugs=tuple(query.slug),
            search=query.search,
            area=self._build_area(query),
            include_inactive=include_inactive,
        )
        return await self._locations.find_page(
            location_filter, limit=query.limit, offset=query.offset
        )

    async def get(
        self, location_type: LocationType, slug: str, *, include_inactive: bool = False
    ) -> Location:
        location = await self._locations.get_by_slug(
            location_type, slug, include_inactive=include_inactive
        )
        if location is None:
            raise NotFoundError(f"No {location_type} with slug '{slug}'")
        return location

    async def create_checkpoint(self, data: CheckpointCreate) -> Location:
        await self._reject_used_slug(data.slug)
        checkpoint = Location(
            type=LocationType.CHECKPOINT,
            slug=data.slug,
            cities=await self._find_cities(data.cities),
            # Set to None, not left out, so the new object never tries to load them.
            start_city=None,
            end_city=None,
            **data.model_dump(include=PLAIN_FIELDS),
        )
        await self._locations.add(checkpoint)
        return checkpoint

    async def create_road(self, data: RoadCreate) -> Location:
        await self._reject_used_slug(data.slug)
        ends = await self._find_cities([data.start_city, data.end_city])
        road = Location(
            type=LocationType.ROAD,
            slug=data.slug,
            **data.model_dump(include=PLAIN_FIELDS),
        )
        self._set_road_ends(road, ends)
        await self._locations.add(road)
        return road

    async def change_checkpoint(self, slug: str, change: CheckpointChange) -> Location:
        checkpoint = await self.get(LocationType.CHECKPOINT, slug, include_inactive=True)
        self._copy_plain_fields(checkpoint, change)
        if change.cities is not None:
            checkpoint.cities = await self._find_cities(change.cities)
        await self._locations.save()
        return checkpoint

    async def change_road(self, slug: str, change: RoadChange) -> Location:
        road = await self.get(LocationType.ROAD, slug, include_inactive=True)
        self._copy_plain_fields(road, change)
        if change.start_city is not None or change.end_city is not None:
            # The database guarantees that a road has both ends.
            start_slug, end_slug = [city.slug for city in (road.start_city, road.end_city) if city]
            ends = await self._find_cities(
                [change.start_city or start_slug, change.end_city or end_slug]
            )
            self._set_road_ends(road, ends)
        await self._locations.save()
        return road

    async def delete(self, location_type: LocationType, slug: str) -> None:
        location = await self.get(location_type, slug, include_inactive=True)
        await self._locations.delete(location)

    async def _reject_used_slug(self, slug: str) -> None:
        if await self._locations.slug_exists(slug):
            raise ConflictError(f"The slug '{slug}' is already used by a checkpoint or road")

    async def _find_cities(self, slugs: Sequence[str]) -> list[City]:
        """Return the cities in the order given, once each, or fail naming the missing ones."""
        unique_slugs = list(dict.fromkeys(slugs))
        found = {city.slug: city for city in await self._cities.find_by_slugs(unique_slugs)}
        missing = [slug for slug in unique_slugs if slug not in found]
        if missing:
            raise InvalidInputError(f"No city with slug {', '.join(map(repr, missing))}")
        return [found[slug] for slug in unique_slugs]

    @staticmethod
    def _copy_plain_fields(location: Location, change: CheckpointChange | RoadChange) -> None:
        for field, value in change.changes().items():
            if field in PLAIN_FIELDS:
                setattr(location, field, value)

    @staticmethod
    def _set_road_ends(road: Location, ends: list[City]) -> None:
        """Set both ends, which are also the road's cities. Equal ends arrive here as one city."""
        if len(ends) != 2:
            raise InvalidInputError("A road must end in a different city")
        road.start_city, road.end_city = ends
        road.cities = ends

    @staticmethod
    def _build_area(query: LocationQuery) -> SearchArea | None:
        if query.lat is None or query.lng is None:
            return None
        return SearchArea(latitude=query.lat, longitude=query.lng, radius_meters=query.radius_m)
