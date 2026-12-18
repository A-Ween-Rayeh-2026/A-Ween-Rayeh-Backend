from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, TypeAdapter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import City, Location, LocationType

DATA_FOLDER = Path(__file__).parent / "data"


class CitySeed(BaseModel):
    slug: str
    name_ar: str
    name_en: str
    latitude: float
    longitude: float
    # Where the position came from, so it can be checked: openstreetmap.org/<osm_element>
    osm_element: str


class CheckpointSeed(CitySeed):
    cities: list[str]


@dataclass(frozen=True)
class AddedCounts:
    cities: int
    checkpoints: int


def load_cities() -> list[CitySeed]:
    return TypeAdapter(list[CitySeed]).validate_json((DATA_FOLDER / "cities.json").read_bytes())


def load_checkpoints() -> list[CheckpointSeed]:
    return TypeAdapter(list[CheckpointSeed]).validate_json(
        (DATA_FOLDER / "checkpoints.json").read_bytes()
    )


async def seed_database(session: AsyncSession) -> AddedCounts:
    """Add items whose slug is missing. Existing ones stay as they are, with any admin edits."""
    cities = {city.slug: city for city in await session.scalars(select(City))}
    new_cities = [
        City(**seed.model_dump(exclude={"osm_element"}))
        for seed in load_cities()
        if seed.slug not in cities
    ]
    cities |= {city.slug: city for city in new_cities}

    existing_slugs = set(await session.scalars(select(Location.slug)))
    new_checkpoints = [
        Location(
            **seed.model_dump(exclude={"osm_element", "cities"}),
            type=LocationType.CHECKPOINT,
            cities=[cities[slug] for slug in seed.cities],
        )
        for seed in load_checkpoints()
        if seed.slug not in existing_slugs
    ]

    session.add_all([*new_cities, *new_checkpoints])
    await session.commit()
    return AddedCounts(cities=len(new_cities), checkpoints=len(new_checkpoints))
