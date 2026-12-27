from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LocationType
from app.models.city import City
from app.repositories.location_repository import LocationFilter, LocationRepository
from app.seed.seeder import SeedData, Seeder


async def test_seeding_twice_adds_everything_once(session: AsyncSession) -> None:
    first = await Seeder(session, SeedData()).run()
    second = await Seeder(session, SeedData()).run()

    data = SeedData()
    assert (first.cities, first.checkpoints) == (len(data.cities()), len(data.checkpoints()))
    assert (second.cities, second.checkpoints) == (0, 0)


async def test_seeding_keeps_admin_edits(session: AsyncSession) -> None:
    await Seeder(session, SeedData()).run()
    nablus = await session.scalar(select(City).where(City.slug == "nablus"))
    assert nablus is not None
    nablus.name_en = "Edited"
    await session.commit()

    await Seeder(session, SeedData()).run()

    await session.refresh(nablus)
    assert nablus.name_en == "Edited"


async def test_seeded_checkpoint_is_linked_to_its_cities(session: AsyncSession) -> None:
    await Seeder(session, SeedData()).run()
    session.expunge_all()

    page = await LocationRepository(session).find_page(
        LocationFilter(type=LocationType.CHECKPOINT, slugs=("qalandia",)), limit=1, offset=0
    )

    [match] = page.items
    assert {city.slug for city in match.location.cities} == {"ramallah", "jerusalem"}
