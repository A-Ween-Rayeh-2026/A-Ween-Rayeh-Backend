"""Adds the starting cities and checkpoints. Run with `python -m app.seed`."""

import asyncio

from app.core.database import engine, session_factory
from app.seed.seeder import seed_database


async def main() -> None:
    async with session_factory() as session:
        added = await seed_database(session)
    await engine.dispose()
    print(f"Added {added.cities} cities and {added.checkpoints} checkpoints")


asyncio.run(main())
