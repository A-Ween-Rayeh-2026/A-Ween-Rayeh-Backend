import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.city_repository import CityRepository
from tests.factories import build_city


@pytest.fixture
async def cities(session: AsyncSession) -> CityRepository:
    session.add_all(
        [
            build_city("ramallah", name_ar="رام الله", name_en="Ramallah"),
            build_city("nablus", name_ar="نابلس", name_en="Nablus"),
            build_city("jenin", name_ar="جنين", name_en="Jenin"),
        ]
    )
    await session.commit()
    return CityRepository(session)


async def test_page_is_sorted_and_counts_all_matches(cities: CityRepository) -> None:
    page = await cities.find_page(search=None, limit=2, offset=1)

    assert [city.slug for city in page.items] == ["nablus", "ramallah"]
    assert page.total == 3


@pytest.mark.parametrize("search", ["نابل", "NAB"])
async def test_search_matches_part_of_either_name(cities: CityRepository, search: str) -> None:
    page = await cities.find_page(search=search, limit=10, offset=0)

    assert [city.slug for city in page.items] == ["nablus"]
    assert page.total == 1


async def test_get_by_slug(cities: CityRepository) -> None:
    city = await cities.get_by_slug("jenin")

    assert city is not None
    assert city.name_en == "Jenin"
    assert await cities.get_by_slug("missing") is None
