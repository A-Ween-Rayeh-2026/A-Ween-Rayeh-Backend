"""Adds the starting cities and checkpoints. Run with `python -m app.seed`."""

import asyncio

from app.core.database import engine, session_factory
from app.seed.seeder import SeedData, Seeder


class SeedCommand:
    """The command line tool: seeds the database and reports what it added."""

    def run(self) -> None:
        asyncio.run(self._seed())

    async def _seed(self) -> None:
        async with session_factory() as session:
            added = await Seeder(session, SeedData()).run()
        await engine.dispose()
        print(f"Added {added.cities} cities and {added.checkpoints} checkpoints")


SeedCommand().run()
