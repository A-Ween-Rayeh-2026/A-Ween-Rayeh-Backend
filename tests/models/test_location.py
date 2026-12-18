import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import City, Location, LocationType
from tests.factories import build_checkpoint, build_city, build_road


async def test_location_can_belong_to_two_cities(session: AsyncSession) -> None:
    session.add(build_checkpoint([build_city("nablus"), build_city("ramallah")]))
    await session.commit()
    session.expunge_all()

    location = await session.scalar(select(Location).options(selectinload(Location.cities)))

    assert location is not None
    assert location.type is LocationType.CHECKPOINT
    assert location.name_ar == "زعترة"
    assert location.is_active
    assert {city.slug for city in location.cities} == {"nablus", "ramallah"}


async def test_road_without_both_ends_is_rejected(session: AsyncSession) -> None:
    session.add(build_road(build_city("nablus"), build_city("ramallah"), end_city=None))

    with pytest.raises(IntegrityError, match="ck_locations_road_ends"):
        await session.commit()


async def test_road_with_the_same_city_at_both_ends_is_rejected(session: AsyncSession) -> None:
    nablus = build_city("nablus")
    session.add(build_road(nablus, build_city("ramallah"), end_city=nablus))

    with pytest.raises(IntegrityError, match="ck_locations_different_road_ends"):
        await session.commit()


async def test_checkpoint_with_road_end_is_rejected(session: AsyncSession) -> None:
    city = build_city()
    session.add(build_checkpoint([city], start_city=city))

    with pytest.raises(IntegrityError, match="ck_locations_road_ends"):
        await session.commit()


async def test_duplicate_location_slug_is_rejected(session: AsyncSession) -> None:
    city = build_city()
    session.add_all([build_checkpoint([city]), build_checkpoint([city])])

    with pytest.raises(IntegrityError, match="uq_locations_slug"):
        await session.commit()


async def test_impossible_latitude_is_rejected(session: AsyncSession) -> None:
    session.add(build_checkpoint([build_city()], latitude=91))

    with pytest.raises(IntegrityError, match="ck_locations_latitude_range"):
        await session.commit()


async def test_impossible_city_longitude_is_rejected(session: AsyncSession) -> None:
    session.add(build_city(longitude=181))

    with pytest.raises(IntegrityError, match="ck_cities_longitude_range"):
        await session.commit()


async def test_city_with_locations_cannot_be_deleted(session: AsyncSession) -> None:
    city = build_city()
    session.add(build_checkpoint([city]))
    await session.commit()

    await session.delete(city)

    with pytest.raises(IntegrityError, match="fk_location_cities_city_id_cities"):
        await session.commit()


@pytest.mark.parametrize("attempt", [1, 2])
async def test_committed_rows_do_not_leak_between_tests(
    session: AsyncSession, attempt: int
) -> None:
    session.add(build_city())
    await session.commit()

    assert await session.scalar(select(func.count()).select_from(City)) == 1
