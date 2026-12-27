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


class SeedData:
    """Reads the starting cities and checkpoints from the JSON files in `data/`."""

    def __init__(self, folder: Path = DATA_FOLDER) -> None:
        self._folder = folder

    def cities(self) -> list[CitySeed]:
        return TypeAdapter(list[CitySeed]).validate_json(self._read("cities.json"))

    def checkpoints(self) -> list[CheckpointSeed]:
        return TypeAdapter(list[CheckpointSeed]).validate_json(self._read("checkpoints.json"))

    def _read(self, name: str) -> bytes:
        return (self._folder / name).read_bytes()


class Seeder:
    """Adds items whose slug is missing. Existing ones stay as they are, with any admin edits."""

    def __init__(self, session: AsyncSession, data: SeedData) -> None:
        self._session = session
        self._data = data

    async def run(self) -> AddedCounts:
        cities = {city.slug: city for city in await self._session.scalars(select(City))}
        new_cities = [
            City(**seed.model_dump(exclude={"osm_element"}))
            for seed in self._data.cities()
            if seed.slug not in cities
        ]
        cities |= {city.slug: city for city in new_cities}

        existing_slugs = set(await self._session.scalars(select(Location.slug)))
        new_checkpoints = [
            Location(
                **seed.model_dump(exclude={"osm_element", "cities"}),
                type=LocationType.CHECKPOINT,
                cities=[cities[slug] for slug in seed.cities],
            )
            for seed in self._data.checkpoints()
            if seed.slug not in existing_slugs
        ]

        self._session.add_all([*new_cities, *new_checkpoints])
        await self._session.commit()
        return AddedCounts(cities=len(new_cities), checkpoints=len(new_checkpoints))
