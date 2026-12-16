import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import City, Location, LocationType


def build_city(slug: str = "nablus") -> City:
    return City(slug=slug, name_ar="نابلس", name_en="Nablus", latitude=32.22, longitude=35.26)


def build_location(cities: list[City], slug: str = "zaatara", latitude: float = 32.12) -> Location:
    return Location(
        type=LocationType.CHECKPOINT,
        slug=slug,
        name_ar="زعترة",
        name_en="Za'atara",
        latitude=latitude,
        longitude=35.25,
        cities=cities,
    )


async def test_location_can_belong_to_two_cities(session: AsyncSession) -> None:
    session.add(build_location([build_city("nablus"), build_city("ramallah")]))
    await session.commit()
    session.expunge_all()

    location = await session.scalar(select(Location).options(selectinload(Location.cities)))

    assert location is not None
    assert location.type is LocationType.CHECKPOINT
    assert location.name_ar == "زعترة"
    assert location.is_active
    assert {city.slug for city in location.cities} == {"nablus", "ramallah"}


async def test_road_stores_its_two_ends(session: AsyncSession) -> None:
    road = build_location([build_city()])
    road.type = LocationType.ROAD
    road.start_name_ar, road.start_name_en = "نابلس", "Nablus"
    road.end_name_ar, road.end_name_en = "رام الله", "Ramallah"
    session.add(road)

    await session.commit()


async def test_road_without_both_ends_is_rejected(session: AsyncSession) -> None:
    road = build_location([build_city()])
    road.type = LocationType.ROAD
    road.start_name_ar, road.start_name_en = "نابلس", "Nablus"
    session.add(road)

    with pytest.raises(IntegrityError, match="ck_locations_road_ends"):
        await session.commit()


async def test_checkpoint_with_road_end_is_rejected(session: AsyncSession) -> None:
    checkpoint = build_location([build_city()])
    checkpoint.start_name_en = "Nablus"
    session.add(checkpoint)

    with pytest.raises(IntegrityError, match="ck_locations_road_ends"):
        await session.commit()


async def test_duplicate_location_slug_is_rejected(session: AsyncSession) -> None:
    city = build_city()
    session.add_all([build_location([city]), build_location([city])])

    with pytest.raises(IntegrityError, match="uq_locations_slug"):
        await session.commit()


async def test_impossible_latitude_is_rejected(session: AsyncSession) -> None:
    session.add(build_location([build_city()], latitude=91))

    with pytest.raises(IntegrityError, match="ck_locations_latitude_range"):
        await session.commit()


async def test_impossible_city_longitude_is_rejected(session: AsyncSession) -> None:
    city = build_city()
    city.longitude = 181
    session.add(city)

    with pytest.raises(IntegrityError, match="ck_cities_longitude_range"):
        await session.commit()


async def test_city_with_locations_cannot_be_deleted(session: AsyncSession) -> None:
    city = build_city()
    session.add(build_location([city]))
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
