from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LocationType
from app.repositories.location_repository import LocationFilter, LocationRepository, SearchArea
from tests.factories import build_checkpoint, build_city, build_road


@pytest.fixture
async def locations(session: AsyncSession) -> LocationRepository:
    nablus, ramallah = build_city("nablus"), build_city("ramallah")
    session.add_all(
        [
            build_checkpoint([nablus], "huwara", name_ar="حوارة", name_en="Huwara", latitude=32.17),
            build_checkpoint([nablus, ramallah], "zaatara", latitude=32.12),
            build_checkpoint(
                [ramallah], "qalandia", name_ar="قلنديا", name_en="Qalandia", latitude=31.86
            ),
            build_checkpoint([nablus], "removed", is_active=False),
            build_road(nablus, ramallah, "nablus-ramallah"),
        ]
    )
    await session.commit()
    session.expunge_all()
    return LocationRepository(session)


async def find_slugs(locations: LocationRepository, **conditions: Any) -> list[str]:
    page = await locations.find_page(
        LocationFilter(type=LocationType.CHECKPOINT, **conditions), limit=10, offset=0
    )
    assert page.total == len(page.items)
    return [match.location.slug for match in page.items]


async def test_lists_only_active_locations_of_the_type(locations: LocationRepository) -> None:
    assert await find_slugs(locations) == ["huwara", "qalandia", "zaatara"]


async def test_location_in_two_requested_cities_appears_once(
    locations: LocationRepository,
) -> None:
    found = await find_slugs(locations, city_slugs=("nablus", "ramallah"))

    assert found == ["huwara", "qalandia", "zaatara"]


async def test_filters_are_combined(locations: LocationRepository) -> None:
    assert await find_slugs(locations, city_slugs=("ramallah",)) == ["qalandia", "zaatara"]
    assert await find_slugs(locations, city_slugs=("ramallah",), slugs=("zaatara", "huwara")) == [
        "zaatara"
    ]


@pytest.mark.parametrize("search", ["حوا", "HUW"])
async def test_search_matches_part_of_either_name(
    locations: LocationRepository, search: str
) -> None:
    assert await find_slugs(locations, search=search) == ["huwara"]


async def test_search_treats_wildcards_as_text(locations: LocationRepository) -> None:
    assert await find_slugs(locations, search="%") == []


async def test_area_returns_nearest_first_with_distance(locations: LocationRepository) -> None:
    area = SearchArea(latitude=32.13, longitude=35.25, radius_meters=5_000)

    page = await locations.find_page(
        LocationFilter(type=LocationType.CHECKPOINT, area=area), limit=10, offset=0
    )

    assert [match.location.slug for match in page.items] == ["zaatara", "huwara"]
    # One degree of latitude is about 111.2 km.
    assert page.items[0].distance_meters == pytest.approx(1_112, abs=2)
    assert page.items[1].distance_meters == pytest.approx(4_448, abs=2)


async def test_area_excludes_locations_outside_the_radius(locations: LocationRepository) -> None:
    area = SearchArea(latitude=32.13, longitude=35.25, radius_meters=1_100)

    assert await find_slugs(locations, area=area) == []


async def test_page_limits_items_but_counts_all(locations: LocationRepository) -> None:
    page = await locations.find_page(
        LocationFilter(type=LocationType.CHECKPOINT), limit=1, offset=1
    )

    assert [match.location.slug for match in page.items] == ["qalandia"]
    assert page.items[0].distance_meters is None
    assert page.total == 3


async def test_get_by_slug_loads_cities(locations: LocationRepository) -> None:
    location = await locations.get_by_slug(LocationType.CHECKPOINT, "zaatara")

    assert location is not None
    assert {city.slug for city in location.cities} == {"nablus", "ramallah"}


async def test_road_is_loaded_with_the_cities_at_its_ends(locations: LocationRepository) -> None:
    page = await locations.find_page(LocationFilter(type=LocationType.ROAD), limit=10, offset=0)

    [match] = page.items
    assert match.location.start_city is not None
    assert match.location.end_city is not None
    assert match.location.start_city.slug == "nablus"
    assert match.location.end_city.slug == "ramallah"


@pytest.mark.parametrize("slug", ["missing", "removed", "nablus-ramallah"])
async def test_get_by_slug_ignores_missing_inactive_and_other_types(
    locations: LocationRepository, slug: str
) -> None:
    assert await locations.get_by_slug(LocationType.CHECKPOINT, slug) is None
